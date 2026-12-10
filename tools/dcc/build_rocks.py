#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-007 cliff outcrops & stream boulders (DEC-045 Wave 2A Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 1 Option C — Golden Loess & Sandstone, VR-P0-06):
  - Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx   (<= 4,500 tris, H 18.0 m, R <= 12.0 m, 1.0 m below origin, UCX_SM_Rock_Cliff_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Cliff_02.fbx   (<= 4,500 tris, H 12.0 m, R <= 8.5 m,  1.0 m below origin, UCX_SM_Rock_Cliff_02_01)
  - Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx (<= 1,800 tris, H 3.2 m,  R <= 3.4 m,  0.5 m below origin, UCX_SM_Rock_Boulder_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Boulder_02.fbx (<= 1,800 tris, H 1.8 m,  R <= 2.5 m,  0.5 m below origin, UCX_SM_Rock_Boulder_02_01)

Wave 2A Remediation fixes (VR-P0-06):
  - Completely replaces stacked horizontal cube/wedding-cake slabs with dramatic, organic, angular
    fractured sandstone crags featuring slanted diagonal fault planes (14-26 deg tectonic dip),
    tapered jagged ridge crests (ZERO flat tabletops or boxy Jenga walls!), irregular weathered ledges,
    flat-grounded embedded bases, clean 6-axis box-projected UV0 in [0.01, 0.99], crease-sharpened
    weathered sandstone normals, and tight convex UCX_ collision hulls.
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
    """Deterministic sharp cellular fracture displacement (F2 - F1) for chiseled sandstone crevices."""
    d1 = 1e9
    d2 = 1e9
    for s_pos, weight in sites:
        d = (p - s_pos).length * weight
        if d < d1:
            d2 = d1
            d1 = d
        elif d < d2:
            d2 = d
    edge = max(0.0, min(1.0, (d2 - d1) * 1.40))
    return edge - 0.5


def _bisect_fracture(bm: bmesh.types.BMesh, plane_co: Vector, plane_no: Vector) -> None:
    """Slice geometry cleanly along a diagonal geological fault plane and cap the fracture facet."""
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


def _add_tapered_crag_spire(
    bm: bmesh.types.BMesh,
    center_xy: Tuple[float, float],
    z_bot: float,
    z_top: float,
    rx: float,
    ry: float,
    yaw_rad: float,
    lean_xy: Tuple[float, float],
    ridge_tilt_xy: Tuple[float, float],
    sides: int,
    rng: random.Random,
) -> None:
    """Build an organic tapered fractured sandstone crag spire peaking in a slanted angular ridge crest.

    Unlike horizontal flat-topped boxes/discs, every ring tapers asymmetrically, leans obliquely
    along geological fault dip, and converges to a sharp diagonal knife-edge ridge crest!
    """
    cx, cy = center_xy
    cyaw, syaw = math.cos(yaw_rad), math.sin(yaw_rad)
    lx_lean, ly_lean = lean_xy
    tx_tilt, ty_tilt = ridge_tilt_xy

    # Irregular angular perimeter angles & jagged crag ribs
    angles = sorted(
        (2.0 * math.pi * i / float(sides)) + rng.uniform(-0.20, 0.20)
        for i in range(sides)
    )
    rib_radii = [rng.uniform(0.72, 1.24) for _ in range(sides)]
    # Pin two opposite sides slightly wider to form a dramatic elongated mountain ridge spine
    for i, ang in enumerate(angles):
        rib_radii[i] *= 1.0 + 0.22 * abs(math.cos(ang))

    # 6 vertical levels from broad embedded talus root -> fractured mid-escarpment -> tapered crag crest
    # Broader upper-mid shoulders avoid skinny shark-fin silhouettes while still peaking in a natural slanted ridge!
    level_specs = [
        (0.00, 1.14, 1.12),  # Broad embedded talus root base
        (0.22, 1.04, 1.00),  # Lower buttress flare
        (0.46, 0.94, 0.86),  # Mid-cliff rugged sandstone shoulder
        (0.68, 0.82, 0.68),  # Upper tapering fractured escarpment
        (0.86, 0.62, 0.44),  # Rugged angular summit crag ridge
        (1.00, 0.36, 0.20),  # Slanted jagged ridge crest (NEVER a flat box tabletop OR razor fin!)
    ]

    rings: List[List[bmesh.types.BMVert]] = []
    span_z = max(z_top - z_bot, 0.5)
    for t_h, scale_x, scale_y in level_specs:
        ring = []
        # Geological oblique strike-dip lean as crag rises
        off_x = cx + lx_lean * (t_h ** 1.15)
        off_y = cy + ly_lean * (t_h ** 1.15)
        z_base = z_bot + t_h * span_z
        # Small natural fracture step offset along flanks (irregular, not horizontal wedding-cake!)
        step_jit = rng.uniform(0.93, 1.08) if 0.1 < t_h < 0.95 else 1.0
        for ang, rm in zip(angles, rib_radii):
            # Local elongated ridge coordinates
            px = math.cos(ang) * rx * rm * scale_x * step_jit * rng.uniform(0.94, 1.06)
            py = math.sin(ang) * ry * rm * scale_y * step_jit * rng.uniform(0.94, 1.06)
            # Rotate into crag yaw orientation
            wx = off_x + (px * cyaw - py * syaw)
            wy = off_y + (px * syaw + py * cyaw)
            # Diagonal geological crest tilt increases smoothly toward summit (zero flat horizontal tops!)
            z_diag = (px * tx_tilt + py * ty_tilt) * (0.25 + 0.75 * t_h)
            # Keep embedded base flat at z_bot
            wz = z_bot if t_h == 0.0 else (z_base + z_diag)
            ring.append(bm.verts.new(Vector((wx, wy, wz))))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        for si in range(sides):
            sn = (si + 1) % sides
            try:
                bm.faces.new((rings[ri][si], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][si]))
            except ValueError:
                pass

    # Cap slanted summit knife-ridge & flat embedded bottom cleanly
    try:
        bm.faces.new(rings[-1])
    except ValueError:
        pass
    try:
        bm.faces.new(list(reversed(rings[0])))
    except ValueError:
        pass


def _apply_box_projected_uv0(bm: bmesh.types.BMesh, tile_scale_m: float) -> None:
    """Assign clean 6-axis box-projected UV0 strictly in [0.01, 0.99] with ZERO polar UV pinching."""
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
    """Build dramatic organic angular fractured stratified sandstone cliff crag (ART-007, VR-P0-06)."""
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    main_yaw = rng.uniform(-0.55, 0.55)
    dip_dir = Vector((math.cos(main_yaw), math.sin(main_yaw), 0.0))
    perp_dir = Vector((-dip_dir.y, dip_dir.x, 0.0))

    # 1. Compose an asymmetric multi-ridge fractured crag massif (ZERO stacked cubes or wedding cakes!)
    # Primary dominant fractured crag spire (leans obliquely with jagged diagonal ridge spine)
    _add_tapered_crag_spire(
        bm,
        center_xy=(-dip_dir.x * max_radius_m * 0.08, -dip_dir.y * max_radius_m * 0.08),
        z_bot=-below_origin_m,
        z_top=height_m * 1.02,
        rx=max_radius_m * 0.62 * aspect_xy[0],
        ry=max_radius_m * 0.54 * aspect_xy[1],
        yaw_rad=main_yaw,
        lean_xy=(dip_dir.x * max_radius_m * 0.22, dip_dir.y * max_radius_m * 0.22),
        ridge_tilt_xy=(0.34, -0.18),
        sides=11,
        rng=rng,
    )

    # Secondary oblique thrust-fault crag shoulder (66-76% height, intersects cleanly with main spine)
    _add_tapered_crag_spire(
        bm,
        center_xy=(
            dip_dir.x * max_radius_m * 0.26 + perp_dir.x * max_radius_m * 0.14,
            dip_dir.y * max_radius_m * 0.26 + perp_dir.y * max_radius_m * 0.14,
        ),
        z_bot=-below_origin_m,
        z_top=height_m * rng.uniform(0.66, 0.76),
        rx=max_radius_m * 0.48 * aspect_xy[0],
        ry=max_radius_m * 0.42 * aspect_xy[1],
        yaw_rad=main_yaw + rng.uniform(0.45, 0.85),
        lean_xy=(dip_dir.x * max_radius_m * 0.18, dip_dir.y * max_radius_m * 0.18),
        ridge_tilt_xy=(-0.30, 0.22),
        sides=9,
        rng=rng,
    )

    # Flanking angular crag buttress on opposite flank (50-62% height)
    _add_tapered_crag_spire(
        bm,
        center_xy=(
            -dip_dir.x * max_radius_m * 0.24 - perp_dir.x * max_radius_m * 0.24,
            -dip_dir.y * max_radius_m * 0.24 - perp_dir.y * max_radius_m * 0.24,
        ),
        z_bot=-below_origin_m,
        z_top=height_m * rng.uniform(0.48, 0.60),
        rx=max_radius_m * 0.44 * aspect_xy[0],
        ry=max_radius_m * 0.36 * aspect_xy[1],
        yaw_rad=main_yaw - rng.uniform(0.55, 1.05),
        lean_xy=(-perp_dir.x * max_radius_m * 0.14, -perp_dir.y * max_radius_m * 0.14),
        ridge_tilt_xy=(0.28, 0.26),
        sides=8,
        rng=rng,
    )

    # Lower weathered talus spur anchoring cliff into mountain slope (32-44% height)
    _add_tapered_crag_spire(
        bm,
        center_xy=(
            perp_dir.x * max_radius_m * 0.34 - dip_dir.x * max_radius_m * 0.08,
            perp_dir.y * max_radius_m * 0.34 - dip_dir.y * max_radius_m * 0.08,
        ),
        z_bot=-below_origin_m,
        z_top=height_m * rng.uniform(0.32, 0.44),
        rx=max_radius_m * 0.38,
        ry=max_radius_m * 0.32,
        yaw_rad=main_yaw + rng.uniform(1.1, 1.6),
        lean_xy=(perp_dir.x * max_radius_m * 0.10, perp_dir.y * max_radius_m * 0.10),
        ridge_tilt_xy=(-0.26, -0.22),
        sides=7,
        rng=rng,
    )

    # 2. Carve coarse slanted diagonal fault cleavage planes BEFORE final subdivision + Voronoi/strata sculpting
    #    so EVERY fractured face receives natural chiseled sandstone texture (ZERO ruler-flat plane slices!)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    for fi in range(6):
        ang = (fi * 2.0 * math.pi / 6.0) + rng.uniform(-0.28, 0.28)
        elev = math.radians(rng.uniform(24.0, 52.0))
        no = Vector((math.cos(ang) * math.cos(elev), math.sin(ang) * math.cos(elev), math.sin(elev))).normalized()
        cut_dist = max_radius_m * rng.uniform(0.70, 0.92)
        co = Vector((
            math.cos(ang) * cut_dist * aspect_xy[0],
            math.sin(ang) * cut_dist * aspect_xy[1],
            height_m * rng.uniform(0.36, 0.78),
        ))
        _bisect_fracture(bm, co, no)

    # Subdivide cleanly AFTER coarse diagonal cleavage so sculpted sandstone detail wraps every crag face!
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")

    # 3. Sculpt slanted diagonal geological strata ledges + crisp Voronoi rock fault crevices
    sites_macro = [
        (
            Vector((
                rng.uniform(-max_radius_m * 0.95, max_radius_m * 0.95),
                rng.uniform(-max_radius_m * 0.95, max_radius_m * 0.95),
                rng.uniform(-below_origin_m, height_m * 1.05),
            )),
            rng.uniform(0.85, 1.35) / max(max_radius_m * 0.46, 1.0),
        )
        for _ in range(28)
    ]
    sites_micro = [
        (
            Vector((
                rng.uniform(-max_radius_m, max_radius_m),
                rng.uniform(-max_radius_m, max_radius_m),
                rng.uniform(-below_origin_m, height_m),
            )),
            rng.uniform(1.8, 2.7) / max(max_radius_m * 0.42, 1.0),
        )
        for _ in range(36)
    ]

    # Slanted tectonic bedding planes (tilted ~15 deg so sandstone strata cut diagonally across the crag!)
    dip_a = rng.uniform(0.16, 0.26) * (1.0 if rng.random() > 0.5 else -1.0)
    dip_b = rng.uniform(0.10, 0.20) * (1.0 if rng.random() > 0.5 else -1.0)
    bed_planes = sorted(rng.uniform(-below_origin_m, height_m * 1.1) for _ in range(11))
    bed_juts = [rng.uniform(-0.42, 0.48) for _ in bed_planes]

    bm.normal_update()
    for v in bm.verts:
        v_mac = _voronoi_angular_relief(v.co, sites_macro)
        v_mic = _voronoi_angular_relief(v.co, sites_micro)
        n = v.normal if v.normal.length > 1e-4 else v.co.normalized()

        z_tilted = v.co.z + dip_a * v.co.x + dip_b * v.co.y
        strata_off = 0.0
        for bp, bj in zip(bed_planes, bed_juts):
            t_b = max(0.0, min(1.0, (z_tilted - bp) / 0.45))
            strata_off += bj * (t_b * t_b * (3.0 - 2.0 * t_b))

        r_xy = Vector((v.co.x, v.co.y, 0.0))
        r_dir = r_xy.normalized() if r_xy.length > 1e-4 else Vector((1.0, 0.0, 0.0))
        h_mask = max(0.0, min(1.0, (v.co.z + below_origin_m) / max(height_m * 0.18, 0.5)))

        disp_n = (v_mac * max_radius_m * 0.14 + v_mic * max_radius_m * 0.05) * h_mask
        v.co += n * disp_n
        v.co.x += r_dir.x * (strata_off * 0.30 * h_mask)
        v.co.y += r_dir.y * (strata_off * 0.30 * h_mask)
        v.co.z += v_mac * height_m * 0.042 * h_mask

    # Slice flat embedded base cleanly so cliff embeds solidly into slopes
    _bisect_fracture(bm, Vector((0.0, 0.0, -below_origin_m)), Vector((0.0, 0.0, -1.0)))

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
    """Build organic fractured sandstone boulder with angular sloped ridge crown (ZERO flat hexagonal table!)."""
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    # Start from a clean organic icosphere (subdiv=2) scaled asymmetrically -> carve diagonal fracture facets
    # (Starting from an icosphere before diagonal cleavage avoids cube-corner artifacts while keeping crisp facets!)
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)

    total_h = height_m + below_origin_m
    for v in bm.verts:
        # Organic asymmetric elongated boulder proportions (wider low belly, tapering shoulder)
        z_01 = 0.5 * (v.co.z + 1.0)
        belly = 1.12 - 0.34 * (z_01 ** 1.35)
        v.co.x *= max_radius_m * 0.92 * aspect_xy[0] * belly
        v.co.y *= max_radius_m * 0.92 * aspect_xy[1] * belly
        v.co.z = -below_origin_m + z_01 * total_h

    # Carve 11 diagonal geological cleavage facets around flanks & upper shoulders (24-66 deg slopes!)
    # Creates natural pitched weathered sandstone ridges across the top — NEVER a flat horizontal table cap!
    for i in range(8):
        ang = (i * 2.0 * math.pi / 8.0) + rng.uniform(-0.26, 0.26)
        elev = math.radians(rng.uniform(18.0, 48.0))
        no = Vector((math.cos(ang) * math.cos(elev), math.sin(ang) * math.cos(elev), math.sin(elev))).normalized()
        cut_r = max_radius_m * rng.uniform(0.68, 0.90)
        co = Vector((
            math.cos(ang) * cut_r * aspect_xy[0],
            math.sin(ang) * cut_r * aspect_xy[1],
            height_m * rng.uniform(0.24, 0.62),
        ))
        _bisect_fracture(bm, co, no)

    # 3 steep-to-moderate pitched crown cleavage planes meeting in an organic off-center ridge crest
    crown_base_az = rng.uniform(0.0, 2.0 * math.pi)
    for i in range(3):
        ang = crown_base_az + i * (2.0 * math.pi / 3.0) + rng.uniform(-0.32, 0.32)
        tilt = math.radians(rng.uniform(28.0, 46.0))  # Slanted ridge facets, NOT 6-deg flat table!
        no = Vector((math.cos(ang) * math.sin(tilt), math.sin(ang) * math.sin(tilt), math.cos(tilt))).normalized()
        co = Vector((
            math.cos(ang) * max_radius_m * 0.14,
            math.sin(ang) * max_radius_m * 0.14,
            height_m * rng.uniform(0.84, 0.98),
        ))
        _bisect_fracture(bm, co, no)

    # Subdivide cleanly for crisp fractured sandstone micro-relief (~1,200-1,650 tris <= 1,800)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")

    sites_macro = [
        (
            Vector((
                rng.uniform(-max_radius_m, max_radius_m),
                rng.uniform(-max_radius_m, max_radius_m),
                rng.uniform(-below_origin_m, height_m),
            )),
            rng.uniform(0.95, 1.45) / max(max_radius_m * 0.46, 0.5),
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
            rng.uniform(1.9, 2.8) / max(max_radius_m * 0.44, 0.5),
        )
        for _ in range(30)
    ]
    dip_a = rng.uniform(0.16, 0.28) * (1.0 if rng.random() > 0.5 else -1.0)
    strata_z = sorted(rng.uniform(-below_origin_m * 0.4, height_m * 0.95) for _ in range(7))
    strata_dx = [rng.uniform(-0.07, 0.07) * max_radius_m for _ in strata_z]

    bm.normal_update()
    for v in bm.verts:
        v_mac = _voronoi_angular_relief(v.co, sites_macro)
        v_mic = _voronoi_angular_relief(v.co, sites_micro)
        n = v.normal if v.normal.length > 1e-4 else v.co.normalized()
        z_t = v.co.z + dip_a * v.co.x
        step_shift = sum(sd * max(0.0, min(1.0, (z_t - sz) / 0.25)) for sz, sd in zip(strata_z, strata_dx)) * 0.34
        r_xy = Vector((v.co.x, v.co.y, 0.0))
        r_dir = r_xy.normalized() if r_xy.length > 1e-4 else Vector((1.0, 0.0, 0.0))
        v.co += n * (v_mac * max_radius_m * 0.12 + v_mic * max_radius_m * 0.042)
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
    while len(bm.faces) > max_tris - 80:
        edges = sorted(bm.edges, key=lambda e: e.calc_length())
        batch = edges[: max(12, (len(bm.faces) - (max_tris - 140)) // 3)]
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

    # Collect convex collision hull points BEFORE crease edge splitting
    all_pts = [(v.co.x, v.co.y, v.co.z) for v in bm.verts]
    step = max(1, len(all_pts) // 56)
    hull_pts: List[Tuple[float, float, float]] = all_pts[::step]
    hull_pts.append((0.0, 0.0, height_m * 0.95))
    hull_pts.append((0.0, 0.0, -below_origin_m * 0.95))

    # Split sharp geological ridge creases (> 48 deg dihedral) so major fault ridges stay crisp
    # while gently weathered sandstone planes blend seamlessly without hard artificial cut seams!
    bm.normal_update()
    sharp_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(48.0)
    ]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)

    # Clean 6-axis box-projected UV0 (zero polar UV pinching!)
    _apply_box_projected_uv0(bm, tile_scale_m=tile_scale_m)

    obj = finalize_render_mesh(bm, name, "M_MurimRock", smooth_shading=True)
    tri_count = len(obj.data.polygons)
    print(f"[ART-007] {name}: {tri_count} tris (H={height_m}m, R<={max_radius_m}m, embed=-{below_origin_m}m)")
    assert tri_count <= max_tris, f"{name} exceeded {max_tris} tris: {tri_count}"

    create_convex_collision_from_points(f"UCX_{name}_01", hull_pts)
    export_ue5_fbx(output_path)


def build_scree_cluster(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    n_rocks: int,
    sloped_wedge: bool,
    max_tris: int,
    seed: int,
) -> None:
    """Build fractured mountain scree/talus rock cluster (ART-007 v0.1.1, DEC-055 Family 1 Option A)."""
    reset_scene_cm()
    rng = random.Random(seed)
    bm = bmesh.new()

    # Compose interlocking angular fractured limestone talus slabs fanning down a hillside wedge
    # Larger anchor blocks uphill (-X) cascading into smaller angular rubble slabs downhill (+X)
    for i in range(n_rocks):
        t = i / float(max(1, n_rocks - 1))
        if sloped_wedge:
            # Cascading scree fan: tallest anchor slabs in back-center, tapering downslope
            ang = rng.uniform(-1.35, 1.35) + (0.0 if i < 2 else (t * 2.2 - 1.1))
            dist = (0.12 if i == 0 else rng.uniform(0.24, 0.72)) * max_radius_m
            cx = math.cos(ang) * dist * 0.95 - (0.28 - 0.52 * t) * max_radius_m
            cy = math.sin(ang) * dist * 0.85
            block_h = height_m * (1.02 if i == 0 else rng.uniform(0.32, 0.78) * (1.0 - 0.45 * t))
            rx = max_radius_m * (0.38 if i == 0 else rng.uniform(0.18, 0.32) * (1.0 - 0.30 * t))
            ry = rx * rng.uniform(0.68, 1.18)
        else:
            # Spreading fractured hillside talus fan
            ang = (i * 2.399963) + rng.uniform(-0.30, 0.30)
            dist = (0.08 if i == 0 else rng.uniform(0.22, 0.68)) * max_radius_m
            cx = math.cos(ang) * dist
            cy = math.sin(ang) * dist
            block_h = height_m * (1.02 if i == 0 else rng.uniform(0.35, 0.78))
            rx = max_radius_m * (0.36 if i == 0 else rng.uniform(0.18, 0.30))
            ry = rx * rng.uniform(0.70, 1.20)

        # Build an angular fractured limestone block in a temp bmesh, then merge
        bm_sub = bmesh.new()
        bmesh.ops.create_icosphere(bm_sub, subdivisions=1, radius=1.0)
        yaw = rng.uniform(0.0, math.pi * 2.0)
        cyaw, syaw = math.cos(yaw), math.sin(yaw)
        tilt_x = rng.uniform(-0.24, 0.24)
        tilt_y = rng.uniform(-0.24, 0.24)
        for v in bm_sub.verts:
            z01 = 0.5 * (v.co.z + 1.0)
            taper = 1.12 - 0.34 * z01
            lx = v.co.x * rx * taper
            ly = v.co.y * ry * taper
            lz = -below_origin_m + z01 * (block_h + below_origin_m)
            wx = cx + (lx * cyaw - ly * syaw) + lz * tilt_x * 0.35
            wy = cy + (lx * syaw + ly * cyaw) + lz * tilt_y * 0.35
            wz = lz + (lx * tilt_x + ly * tilt_y) * 0.30
            v.co = Vector((wx, wy, wz))

        # Carve 4 sharp angular limestone fracture facets per talus slab
        for fi in range(4):
            fang = yaw + fi * (math.pi * 0.5) + rng.uniform(-0.32, 0.32)
            felev = math.radians(rng.uniform(22.0, 56.0))
            fno = Vector((math.cos(fang) * math.cos(felev), math.sin(fang) * math.cos(felev), math.sin(felev))).normalized()
            fco = Vector((
                cx + math.cos(fang) * rx * rng.uniform(0.55, 0.85),
                cy + math.sin(fang) * ry * rng.uniform(0.55, 0.85),
                block_h * rng.uniform(0.35, 0.82),
            ))
            _bisect_fracture(bm_sub, fco, fno)

        bmesh.ops.triangulate(bm_sub, faces=bm_sub.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.subdivide_edges(bm_sub, edges=bm_sub.edges[:], cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm_sub, faces=bm_sub.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")

        # Subtle limestone bedding & chiseled face jitter
        bm_sub.normal_update()
        for v in bm_sub.verts:
            j = (
                math.sin(v.co.x * 2.1 + v.co.z * 3.4 + i)
                + 0.6 * math.cos(v.co.y * 2.7 - v.co.z * 2.3 + seed * 0.1)
            ) * 0.055 * min(rx, ry)
            v.co += v.normal * j

        # Copy slab into master bmesh
        vmap = {}
        for v in bm_sub.verts:
            vmap[v] = bm.verts.new(v.co.copy())
        for f in bm_sub.faces:
            try:
                bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                pass
        bm_sub.free()

    # Slice flat embedded base cleanly so scree cluster embeds solidly into mountain slopes
    _bisect_fracture(bm, Vector((0.0, 0.0, -below_origin_m)), Vector((0.0, 0.0, -1.0)))

    _normalize_and_export_rock(
        bm,
        name=name,
        output_path=output_path,
        height_m=height_m,
        max_radius_m=max_radius_m,
        below_origin_m=below_origin_m,
        tile_scale_m=3.4,
        max_tris=max_tris,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build all 6 ART-007 stratified cliff, boulder & scree FBX meshes (v0.1.1).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Rocks")
    parser.add_argument("--seed", type=int, default=20260107)
    args = parser.parse_args(parse_script_args())

    out_dir = Path(args.output_dir)
    build_cliff_outcrop(
        "SM_Rock_Cliff_01",
        out_dir / "SM_Rock_Cliff_01.fbx",
        height_m=20.0,
        max_radius_m=14.0,
        below_origin_m=1.25,
        aspect_xy=(1.24, 0.86),
        max_tris=6500,
        seed=args.seed + 1,
    )
    build_cliff_outcrop(
        "SM_Rock_Cliff_02",
        out_dir / "SM_Rock_Cliff_02.fbx",
        height_m=14.0,
        max_radius_m=10.5,
        below_origin_m=1.05,
        aspect_xy=(0.94, 1.18),
        max_tris=6500,
        seed=args.seed + 2,
    )
    build_angular_boulder(
        "SM_Rock_Boulder_01",
        out_dir / "SM_Rock_Boulder_01.fbx",
        height_m=3.2,
        max_radius_m=3.4,
        below_origin_m=0.55,
        aspect_xy=(1.15, 0.92),
        max_tris=2200,
        seed=args.seed + 3,
    )
    build_angular_boulder(
        "SM_Rock_Boulder_02",
        out_dir / "SM_Rock_Boulder_02.fbx",
        height_m=1.9,
        max_radius_m=2.6,
        below_origin_m=0.55,
        aspect_xy=(0.90, 1.16),
        max_tris=2200,
        seed=args.seed + 4,
    )
    build_scree_cluster(
        "SM_Rock_Scree_01",
        out_dir / "SM_Rock_Scree_01.fbx",
        height_m=3.5,
        max_radius_m=6.5,
        below_origin_m=0.65,
        n_rocks=9,
        sloped_wedge=True,
        max_tris=2600,
        seed=args.seed + 5,
    )
    build_scree_cluster(
        "SM_Rock_Scree_02",
        out_dir / "SM_Rock_Scree_02.fbx",
        height_m=2.2,
        max_radius_m=5.2,
        below_origin_m=0.55,
        n_rocks=8,
        sloped_wedge=False,
        max_tris=2600,
        seed=args.seed + 6,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
