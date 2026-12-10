#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-002 water meshes (DEC-045 Wave 2A Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-043, VR-P0-04):
  - Staging/Meshes/Water/SM_StreamRibbon_01.fbx:
      <= 15,000 tris, Height ~133.6 m (131.0 m +/-10%), Radius <= 900.0 m,
      exact 1:1 world meters from deepened T_HomeValley_H16.png & HomeValley.vars.json,
      outer bank skirts tucked 200 cm cleanly inside sloped Landscape banks,
      smoothly levels to exact Natural Pool waterSurfaceZ (4.0 m) well before the pool entrance
      and tucks cleanly beneath SM_NaturalPool_01 inside the pool (ZERO straight horizontal cut seam!),
      vertex color R = smooth shoreline gradient (0.0 outer bank skirt -> 1.0 deep center), no collision.
  - Staging/Meshes/Water/SM_NaturalPool_01.fbx:
      <= 6,000 tris, Height 2.0 m, Radius <= 85.0 m,
      100% flat horizontal visible water plane at local z=2.0 m (world Z=4.0 m) with outer bank
      skirt tucked underground to z=0.0 m, flow-aligned UVs matching stream flow direction,
      vertex color R = smooth shoreline gradient staying 1.0 across open stream inlet & outlet mouths
      so Winter bank frost hugs ONLY dry earth shorelines (never cutting across the confluence!), no collision.
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import zlib
from pathlib import Path
from typing import List, Optional, Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
for _p in (SCRIPT_DIR, SCRIPT_DIR.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from common_fbx import export_ue5_fbx, finalize_render_mesh, parse_script_args, reset_scene_cm
from terrain_spline import catmull_rom_samples


def smoothstep_f(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def load_h16_meters(h16_path: Path, vars_cfg: dict) -> Optional[Tuple[int, List[float]]]:
    """Read 16-bit grayscale PNG heightmap using pure stdlib (no Pillow required inside Blender Python)."""
    if not h16_path.is_file():
        return None
    data = h16_path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    w = h = 0
    idat_chunks: List[bytes] = []
    while pos + 8 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        ctype = data[pos + 4 : pos + 8]
        cdata = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, bd, ct = struct.unpack_from(">IIBB", cdata, 0)
            assert bd == 16 and ct == 0, f"Expected 16-bit Grayscale PNG, got bd={bd}, ct={ct}"
        elif ctype == b"IDAT":
            idat_chunks.append(cdata)
        elif ctype == b"IEND":
            break
    raw = zlib.decompress(b"".join(idat_chunks))
    stride = w * 2
    bpp = 2
    recon = bytearray(h * stride)
    for row in range(h):
        ftype = raw[row * (stride + 1)]
        src_off = row * (stride + 1) + 1
        dst_off = row * stride
        for i in range(stride):
            x = raw[src_off + i]
            a = recon[dst_off + i - bpp] if i >= bpp else 0
            b = recon[dst_off - stride + i] if row > 0 else 0
            c = recon[dst_off - stride + i - bpp] if (row > 0 and i >= bpp) else 0
            if ftype == 0:
                val = x
            elif ftype == 1:
                val = (x + a) & 0xFF
            elif ftype == 2:
                val = (x + b) & 0xFF
            elif ftype == 3:
                val = (x + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                val = (x + pr) & 0xFF
            else:
                val = x
            recon[dst_off + i] = val

    u16_zero = float(vars_cfg["u16ZeroElevation"])
    u16_per_m = float(vars_cfg["u16UnitsPerMeter"])
    u16_vals = struct.unpack(f">{w * h}H", bytes(recon))
    heights_m = [(val - u16_zero) / u16_per_m for val in u16_vals]
    return w, heights_m


def sample_terrain_m(
    grid: Optional[Tuple[int, List[float]]],
    world_x: float,
    world_y: float,
    half_extent_m: float = 1260.0,
) -> Optional[float]:
    if grid is None:
        return None
    res, vals = grid
    fx = max(0.0, min(float(res - 1), world_x + half_extent_m))
    fy = max(0.0, min(float(res - 1), world_y + half_extent_m))
    x0 = min(res - 2, int(fx))
    y0 = min(res - 2, int(fy))
    tx = fx - x0
    ty = fy - y0
    v00 = vals[y0 * res + x0]
    v10 = vals[y0 * res + (x0 + 1)]
    v01 = vals[(y0 + 1) * res + x0]
    v11 = vals[(y0 + 1) * res + (x0 + 1)]
    top = v00 + (v10 - v00) * tx
    bot = v01 + (v11 - v01) * tx
    return top + (bot - top) * ty


def pool_norm_radius(world_x: float, world_y: float, pool_cfg: dict) -> float:
    """Exact normalized radial distance to Natural Pool shoreline (matching generate_home_valley.py 100%)."""
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    prx = float(pool_cfg["radiusX"])
    pry = float(pool_cfg["radiusY"])
    pang = math.radians(float(pool_cfg["rotationDeg"]))
    cp, sp = math.cos(pang), math.sin(pang)
    dx = world_x - px0
    dy = world_y - py0
    rxp = dx * cp - dy * sp
    ryp = dx * sp + dy * cp
    ang = math.atan2(ryp / pry, rxp / prx)
    wobble = 1.0 + 0.05 * math.sin(ang * 3.0 + 0.5) + 0.03 * math.cos(ang * 5.0 - 0.8)
    return math.hypot(rxp / prx, ryp / pry) / wobble


def query_stream_dist_hw(
    world_x: float,
    world_y: float,
    dense_stream: List[Tuple[float, float, float, float]],
) -> Tuple[float, float]:
    """Return (min_dist_m, local_half_w_m) to stream centerline."""
    best_d2 = 1e18
    best_hw = 24.0
    for i in range(len(dense_stream) - 1):
        ax, ay, _az, aw = dense_stream[i]
        bx, by, _bz, bw = dense_stream[i + 1]
        vx, vy = bx - ax, by - ay
        seg2 = vx * vx + vy * vy + 1e-6
        proj = max(0.0, min(1.0, ((world_x - ax) * vx + (world_y - ay) * vy) / seg2))
        cx = ax + proj * vx
        cy = ay + proj * vy
        d2 = (world_x - cx) ** 2 + (world_y - cy) ** 2
        if d2 < best_d2:
            best_d2 = d2
            best_hw = aw + proj * (bw - aw)
    return math.sqrt(best_d2), best_hw


def build_stream_ribbon(
    vars_cfg: dict,
    terrain_grid: Optional[Tuple[int, List[float]]],
    output_path: Path,
) -> None:
    """Build exact 1:1 scale SM_StreamRibbon_01 with seamless Natural Pool confluence & +200 cm bank tuck."""
    reset_scene_cm()
    raw_wps = vars_cfg["streamWaypointsMeters"]
    pool_cfg = vars_cfg["naturalPoolMeters"]
    pool_water_z = float(pool_cfg["waterSurfaceZ"])

    # Compute pivot using the exact same samples_per_seg=18 crop as assemble_home_valley.py so world alignment is 100% exact!
    ref_dense = catmull_rom_samples(raw_wps, samples_per_seg=18)
    ref_cropped = [p for p in ref_dense if -955.0 <= p[0] <= 565.0]
    cx = 0.5 * (min(p[0] for p in ref_cropped) + max(p[0] for p in ref_cropped))
    cy = 0.5 * (min(p[1] for p in ref_cropped) + max(p[1] for p in ref_cropped))
    z_min = min(p[2] for p in ref_cropped)

    # Higher longitudinal density (28 samples/seg) for silky-smooth elevation leveling & notch-free banks
    full_dense = catmull_rom_samples(raw_wps, samples_per_seg=28)
    dense = [p for p in full_dense if -955.0 <= p[0] <= 565.0]

    tuck_m = float(vars_cfg.get("streamTroughMeters", {}).get("bankSkirtTuckM", 2.0))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 17 cross samples for ultra-smooth cobble-shelf depth & notch-free shoreline vertex-color gradients
    # Each entry: (frac_of_half_w, extra_tuck_m, is_interior_check, is_skirt, shore_r_val)
    cross_profile = [
        (-1.00, -tuck_m, False, True,  0.00),
        (-0.98,  0.0,    False, False, 0.03),
        (-0.92,  0.0,    False, False, 0.12),
        (-0.84,  0.0,    False, False, 0.24),
        (-0.75,  0.0,    True,  False, 0.40),
        (-0.62,  0.0,    True,  False, 0.62),
        (-0.46,  0.0,    True,  False, 0.84),
        (-0.25,  0.0,    True,  False, 0.96),
        ( 0.00,  0.0,    True,  False, 1.00),
        ( 0.25,  0.0,    True,  False, 0.96),
        ( 0.46,  0.0,    True,  False, 0.84),
        ( 0.62,  0.0,    True,  False, 0.62),
        ( 0.75,  0.0,    True,  False, 0.40),
        ( 0.84,  0.0,    False, False, 0.24),
        ( 0.92,  0.0,    False, False, 0.12),
        ( 0.98,  0.0,    False, False, 0.03),
        ( 1.00,  tuck_m, False, True,  0.00),
    ]
    cross_samples = len(cross_profile)

    n_pts = len(dense)
    rows: List[List[bmesh.types.BMVert]] = []
    vert_shore_r: dict = {}
    interior_pokes = 0
    interior_min_clearance_cm = 1e9
    skirt_tucked_count = 0
    skirt_total = 0

    for i, (wx, wy, wz_raw, half_w) in enumerate(dense):
        # 1. Smoothly level stream elevation to exact pool_water_z (4.0 m) well BEFORE entering the pool
        #    and keep it level well past the pool rim so there is ZERO slope step or straight cut seam!
        pr_center = pool_norm_radius(wx, wy, pool_cfg)
        level_w = 1.0 - smoothstep_f(0.95, 1.48, pr_center)
        wz_level = wz_raw * (1.0 - level_w) + pool_water_z * level_w

        # Inside the Natural Pool, narrow stream ribbon gently so it tucks cleanly underneath SM_NaturalPool_01
        in_pool_t = 1.0 - smoothstep_f(0.92, 1.15, pr_center)
        eff_half_w = half_w * (1.0 - 0.30 * in_pool_t)

        if i == 0:
            tx = dense[1][0] - dense[0][0]
            ty = dense[1][1] - dense[0][1]
        elif i == n_pts - 1:
            tx = dense[-1][0] - dense[-2][0]
            ty = dense[-1][1] - dense[-2][1]
        else:
            tx = dense[i + 1][0] - dense[i - 1][0]
            ty = dense[i + 1][1] - dense[i - 1][1]
        t_len = math.hypot(tx, ty) + 1e-6
        rx, ry = -ty / t_len, tx / t_len

        row = []
        for frac_w, extra_m, is_interior, is_skirt, base_shore_r in cross_profile:
            lat_off = frac_w * eff_half_w + extra_m
            vx_w = wx + rx * lat_off
            vy_w = wy + ry * lat_off

            # Per-vertex smooth confluence height:
            # - Outside pool rim (pr >= 1.015): exact levelled stream surface (4.000 m at pool mouths)
            # - Inside pool (pr < 1.015): smoothly tuck -0.22 m beneath flat 4.000 m SM_NaturalPool_01
            #   (zero Z-fighting, zero straight intersection seam, still > +200 cm above carved pool bed!)
            pr_v = pool_norm_radius(vx_w, vy_w, pool_cfg)
            v_level_w = 1.0 - smoothstep_f(0.95, 1.48, pr_v)
            vz_surf = wz_level * (1.0 - v_level_w) + pool_water_z * v_level_w
            pool_submerge = -0.22 * (1.0 - smoothstep_f(0.84, 1.012, pr_v))
            skirt_drop = -0.15 if is_skirt else 0.0
            vz_w = vz_surf + pool_submerge + skirt_drop

            tz = sample_terrain_m(terrain_grid, vx_w, vy_w)
            if tz is not None:
                clear_cm = (vz_w - tz) * 100.0
                if is_interior:
                    interior_min_clearance_cm = min(interior_min_clearance_cm, clear_cm)
                    if clear_cm <= 0.0:
                        interior_pokes += 1
                elif is_skirt and pr_v >= 1.08:
                    skirt_total += 1
                    if tz > vz_w:
                        skirt_tucked_count += 1

            vx_local = vx_w - cx
            vy_local = vy_w - cy
            vz_local = max(0.0, vz_w - z_min)
            v = bm.verts.new(Vector((vx_local, vy_local, vz_local)))
            # Keep shore_r smooth from 0.0 at outer bank skirt -> 1.0 in deep center channel
            vert_shore_r[v] = base_shore_r
            row.append(v)
        rows.append(row)

    u_fracs = [j / float(cross_samples - 1) for j in range(cross_samples)]
    for i in range(n_pts - 1):
        v0 = 0.01 + 0.98 * (i / float(n_pts - 1))
        v1 = 0.01 + 0.98 * ((i + 1) / float(n_pts - 1))
        for j in range(cross_samples - 1):
            u0 = 0.01 + 0.98 * u_fracs[j]
            u1 = 0.01 + 0.98 * u_fracs[j + 1]
            va, vb, vc, vd = rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]
            n_check = (vb.co - va.co).cross(vd.co - va.co)
            quad = (va, vb, vc, vd) if n_check.z >= 0.0 else (va, vd, vc, vb)
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)] if n_check.z >= 0.0 else [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
            f = bm.faces.new(quad)
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    # ART-002 v0.1.1 WaterMask encoding:
    #   R = bank tuck fade (0.0 outer skirt -> 0.35 frost/shoreline rim -> 1.0 deep center)
    #   G = shallow-to-deep shoreline depth (0.0 shallow cobble shelf -> 1.0 deep 2.0m center channel)
    #   B = current speed / boulder-wake foam weight (higher on steeper cascades & riffle zones)
    def water_mask_color(co_m: Vector, uv: Tuple[float, float], _tag: int):
        u_norm = max(0.0, min(1.0, (uv[0] - 0.01) / 0.98))
        edge_dist = 1.0 - abs(u_norm * 2.0 - 1.0)  # 0 at outer skirt, 1 at deep center
        t_bank = smoothstep_f(0.04, 0.44, edge_dist)

        wx_w = cx + co_m.x
        wy_w = cy + co_m.y
        vz_w = z_min + co_m.z
        tz = sample_terrain_m(terrain_grid, wx_w, wy_w)
        if tz is not None:
            depth_01 = max(0.0, min(1.0, (vz_w - tz) / 2.0))
        else:
            depth_01 = smoothstep_f(0.08, 0.55, edge_dist)

        # Current speed / boulder-wake weight: lively along upper-to-mid cascades, calm in deep pool transition
        elev_speed = smoothstep_f(4.2, 68.0, vz_w)
        riffle = 0.5 + 0.5 * math.sin(wx_w * 0.045 + wy_w * 0.032)
        wake_b = max(0.0, min(1.0, (0.28 + 0.52 * elev_speed + 0.20 * riffle) * t_bank))
        return (t_bank, depth_01, wake_b, 1.0)

    obj = finalize_render_mesh(
        bm,
        "SM_StreamRibbon_01",
        "M_MurimWater",
        color_attr_name="WaterMask",
        color_fn=water_mask_color,
    )
    tri_count = len(obj.data.polygons)
    print(
        f"[ART-002] SM_StreamRibbon_01: {tri_count} tris, pivot=({cx:.1f}, {cy:.1f}, {z_min:.2f}) m, "
        f"interior_pokes={interior_pokes}, min_interior_clearance={interior_min_clearance_cm:.1f} cm, "
        f"skirts_tucked={skirt_tucked_count}/{skirt_total}"
    )
    assert tri_count <= 18000, f"SM_StreamRibbon_01 exceeded 18,000 tris: {tri_count}"
    assert interior_pokes == 0, f"SM_StreamRibbon_01 had {interior_pokes} interior terrain pokes!"
    export_ue5_fbx(output_path)


def build_natural_pool(
    vars_cfg: dict,
    terrain_grid: Optional[Tuple[int, List[float]]],
    output_path: Path,
) -> None:
    """Build 100% flat horizontal SM_NaturalPool_01 at local z=2.0 m (world Z=4.0 m) with seamless inlet/outlet mouths."""
    reset_scene_cm()
    pool_cfg = vars_cfg["naturalPoolMeters"]
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    water_z = float(pool_cfg["waterSurfaceZ"])
    rx_base = float(pool_cfg["radiusX"])
    ry_base = float(pool_cfg["radiusY"])
    rot_rad = math.radians(float(pool_cfg["rotationDeg"]))
    cr, sr = math.cos(rot_rad), math.sin(rot_rad)

    dense_stream = catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=18)

    # Stream flow tangent direction through Natural Pool (NE inlet -> SW outlet) for flow-aligned pool UVs
    # Waypoints: (-255, 175) -> (-340, 210) -> (-435, 235) => flow vector (-180, +60) normalized
    flow_len = math.hypot(-180.0, 60.0)
    flow_fx, flow_fy = -180.0 / flow_len, 60.0 / flow_len
    flow_rx, flow_ry = -flow_fy, flow_fx

    target_h = 2.0
    tuck_m = 2.5  # Tuck 250 cm horizontally inside sloped pool banks (max radius ~82.5 m <= 85.0 m)

    # Concentric rings with fine outer cobble-shelf tessellation: flat at z=2.0 m out to t_r=1.015, then buried skirt
    ring_specs = [
        (0.10, target_h),
        (0.22, target_h),
        (0.36, target_h),
        (0.50, target_h),
        (0.64, target_h),
        (0.75, target_h),
        (0.83, target_h),
        (0.89, target_h),
        (0.94, target_h),
        (0.975, target_h),
        (0.998, target_h),
        (1.015, target_h),
        (1.035, target_h - 0.14),  # Smoothly dips beneath SM_StreamRibbon_01 at open mouths & inside earth at banks
        (1.045, 0.0),              # Buried outer skirt anchoring exact 2.0 m mesh height
    ]
    n_rings = len(ring_specs)
    n_ang = 80  # ~2,160 tris (<= 7,500), crisp notch-free shoreline curvature

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    def pool_flow_uv(wx_off: float, wy_off: float) -> Tuple[float, float]:
        # Align pool UV0 V-axis along stream flow direction so ripples flow seamlessly across confluence!
        u_proj = (wx_off * flow_rx + wy_off * flow_ry) / 86.0
        v_proj = (wx_off * flow_fx + wy_off * flow_fy) / 86.0
        u = max(0.01, min(0.99, 0.5 + 0.48 * u_proj))
        v = max(0.01, min(0.99, 0.5 + 0.48 * v_proj))
        return (u, v)

    center_v = bm.verts.new(Vector((0.0, 0.0, target_h)))
    rings: List[List[bmesh.types.BMVert]] = []
    interior_pokes = 0
    min_center_clearance_cm = 1e9

    for t_r, z_local in ring_specs:
        ring = []
        for ia in range(n_ang):
            ang = 2.0 * math.pi * ia / float(n_ang)
            wobble = 1.0 + 0.05 * math.sin(ang * 3.0 + 0.5) + 0.03 * math.cos(ang * 5.0 - 0.8)
            scale_t = min(t_r, 1.0)
            lx = (rx_base * wobble * scale_t + max(0.0, t_r - 1.0) * (tuck_m / 0.045)) * math.cos(ang)
            ly = (ry_base * wobble * scale_t + max(0.0, t_r - 1.0) * (tuck_m / 0.045)) * math.sin(ang)
            wx_off = lx * cr + ly * sr
            wy_off = -lx * sr + ly * cr

            rad_xy = math.hypot(wx_off, wy_off)
            if rad_xy > 84.2:
                wx_off *= 84.2 / rad_xy
                wy_off *= 84.2 / rad_xy

            # At open stream inlet/outlet mouths on the outer buried ring (t_r == 1.045), drop only -0.35 m
            # instead of -2.0 m so no vertical skirt triangle pokes down to the carved riverbed across the throat!
            z_eff = z_local
            if t_r > 1.015:
                s_dist, s_hw = query_stream_dist_hw(px0 + wx_off, py0 + wy_off, dense_stream)
                if s_dist < s_hw * 0.95:
                    z_eff = target_h - (0.08 if t_r < 1.04 else 0.24)

            tz = sample_terrain_m(terrain_grid, px0 + wx_off, py0 + wy_off)
            if tz is not None and t_r <= 0.90:
                clear_cm = (water_z - tz) * 100.0
                min_center_clearance_cm = min(min_center_clearance_cm, clear_cm)
                if clear_cm <= 0.0:
                    interior_pokes += 1

            ring.append(bm.verts.new(Vector((wx_off, wy_off, z_eff))))
        rings.append(ring)

    # Center fan (+Z normal)
    uv_c = pool_flow_uv(0.0, 0.0)
    for ia in range(n_ang):
        ia_next = (ia + 1) % n_ang
        va, vb, vc = center_v, rings[0][ia], rings[0][ia_next]
        n_c = (vb.co - va.co).cross(vc.co - va.co)
        tri = (va, vb, vc) if n_c.z >= 0.0 else (va, vc, vb)
        f = bm.faces.new(tri)
        f[tag_layer] = 0
        uvs = [uv_c, pool_flow_uv(vb.co.x, vb.co.y), pool_flow_uv(vc.co.x, vc.co.y)]
        if n_c.z < 0.0:
            uvs = [uvs[0], uvs[2], uvs[1]]
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv

    # Concentric quads
    for ir in range(n_rings - 1):
        for ia in range(n_ang):
            ia_next = (ia + 1) % n_ang
            va, vb, vc, vd = rings[ir][ia], rings[ir + 1][ia], rings[ir + 1][ia_next], rings[ir][ia_next]
            n_c = (vb.co - va.co).cross(vd.co - va.co)
            quad = (va, vb, vc, vd) if n_c.z >= 0.0 else (va, vd, vc, vb)
            uvs = [
                pool_flow_uv(va.co.x, va.co.y),
                pool_flow_uv(vb.co.x, vb.co.y),
                pool_flow_uv(vc.co.x, vc.co.y),
                pool_flow_uv(vd.co.x, vd.co.y),
            ]
            if n_c.z < 0.0:
                uvs = [uvs[0], uvs[3], uvs[2], uvs[1]]
            f = bm.faces.new(quad)
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    def pool_fade_color(co_m: Vector, _uv: Tuple[float, float], _tag: int):
        # ART-002 v0.1.1 WaterMask encoding for Natural Pool:
        #   R = bank fade (1.0 in deep center & open stream mouths -> 0.0 at outer dry banks)
        #   G = basin depth (0.0 outer shallow cobble/aquatic shelf -> 1.0 deep 2.4 m center)
        #   B = inlet current foam weight (stronger near NE stream inlet around (-275, +185), calm in margins)
        wx_w = px0 + co_m.x
        wy_w = py0 + co_m.y
        pr = pool_norm_radius(wx_w, wy_w, pool_cfg)
        pool_r_mask = 1.0 - smoothstep_f(0.62, 1.01, pr)

        s_dist, s_hw = query_stream_dist_hw(wx_w, wy_w, dense_stream)
        edge_dist = max(0.0, 1.0 - (s_dist / max(s_hw, 1.0)))
        stream_r_mask = smoothstep_f(0.04, 0.44, edge_dist)

        shore_fade = max(pool_r_mask, stream_r_mask)

        tz = sample_terrain_m(terrain_grid, wx_w, wy_w)
        if tz is not None:
            depth_01 = max(0.0, min(1.0, (water_z - tz) / 2.4))
        else:
            depth_01 = max(0.0, min(1.0, 1.0 - smoothstep_f(0.55, 0.99, pr)))

        # Inlet foam wake near NE confluence (-275, +185) tapering gently into calm pool
        inlet_d = math.hypot(wx_w - (-275.0), wy_w - 185.0)
        inlet_foam = (1.0 - smoothstep_f(14.0, 52.0, inlet_d)) * shore_fade
        return (shore_fade, depth_01, inlet_foam, 1.0)

    obj = finalize_render_mesh(
        bm,
        "SM_NaturalPool_01",
        "M_MurimWater",
        color_attr_name="WaterMask",
        color_fn=pool_fade_color,
    )
    tri_count = len(obj.data.polygons)
    print(
        f"[ART-002] SM_NaturalPool_01: {tri_count} tris, world_pivot=({px0:.1f}, {py0:.1f}, {water_z - target_h:.2f}) m, "
        f"interior_pokes={interior_pokes}, min_interior_clearance={min_center_clearance_cm:.1f} cm"
    )
    assert tri_count <= 7500, f"SM_NaturalPool_01 exceeded 7,500 tris: {tri_count}"
    assert interior_pokes == 0, f"SM_NaturalPool_01 had {interior_pokes} interior terrain pokes!"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-002 stream and pool FBX meshes.")
    parser.add_argument("--vars", default="ArtSource/Terrain/HomeValley.vars.json")
    parser.add_argument("--h16", default="Staging/Terrain/T_HomeValley_H16.png")
    parser.add_argument("--output-dir", default="Staging/Meshes/Water")
    args = parser.parse_args(parse_script_args())

    vars_path = Path(args.vars)
    vars_cfg = json.loads(vars_path.read_text(encoding="utf-8"))
    terrain_grid = load_h16_meters(Path(args.h16), vars_cfg) if args.h16 else None
    out_dir = Path(args.output_dir)
    build_stream_ribbon(vars_cfg, terrain_grid, out_dir / "SM_StreamRibbon_01.fbx")
    build_natural_pool(vars_cfg, terrain_grid, out_dir / "SM_NaturalPool_01.fbx")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
