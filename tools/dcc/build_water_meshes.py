#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-002 water meshes (DEC-045 Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-043):
  - Staging/Meshes/Water/SM_StreamRibbon_01.fbx:
      <= 15,000 tris, Height ~133.6 m (131.0 m +/-10%), Radius <= 900.0 m,
      exact 1:1 world meters from deepened T_HomeValley_H16.png & HomeValley.vars.json,
      outer bank skirts tucked 200 cm cleanly inside sloped Landscape banks,
      vertex color R = bank edge mask (0 edge -> 1 deep center), no collision.
  - Staging/Meshes/Water/SM_NaturalPool_01.fbx:
      <= 6,000 tris, Height 2.0 m, Radius <= 85.0 m,
      100% flat horizontal visible water plane at local z=2.0 m (world Z=4.0 m) with outer bank
      skirt tucked underground to z=0.0 m, vertex color R = shoreline fade (0 edge -> 1 deep center),
      no collision.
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
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import export_ue5_fbx, finalize_render_mesh, parse_script_args, reset_scene_cm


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


def catmull_rom_samples(
    waypoints: List[List[float]], samples_per_seg: int = 18
) -> List[Tuple[float, float, float, float]]:
    pts = [tuple(float(v) for v in w) for w in waypoints]
    n = len(pts)
    out: List[Tuple[float, float, float, float]] = []
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        count = samples_per_seg + (1 if i == n - 2 else 0)
        for s in range(count):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            vals = []
            for k in range(4):
                v = 0.5 * (
                    2.0 * p1[k]
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                vals.append(v)
            out.append((vals[0], vals[1], vals[2], vals[3]))
    return out


def build_stream_ribbon(
    vars_cfg: dict,
    terrain_grid: Optional[Tuple[int, List[float]]],
    output_path: Path,
) -> None:
    """Build exact 1:1 scale SM_StreamRibbon_01 with +200 cm bank tuck skirts and zero terrain poke."""
    reset_scene_cm()
    raw_wps = vars_cfg["streamWaypointsMeters"]
    # Interpolate FULL waypoint chain first so Catmull-Rom tangents match generate_home_valley.py 100%,
    # then crop to NE spring (X=+560 m, Z=135.0 m) -> south exit (X=-950 m, Z=1.4 m).
    # Exact 1:1 XY & Z meters: H = 133.6 m (inside 131.0 m +/-10%), Radius ~805 m (<= 900 m).
    full_dense = catmull_rom_samples(raw_wps, samples_per_seg=18)
    dense = [p for p in full_dense if -955.0 <= p[0] <= 565.0]

    xs = [p[0] for p in dense]
    ys = [p[1] for p in dense]
    zs = [p[2] for p in dense]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    z_min = min(zs)

    tuck_m = float(vars_cfg.get("streamTroughMeters", {}).get("bankSkirtTuckM", 2.0))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 11 cross samples defined relative to half_w (interior <= 0.84*half_w, waterline = 0.98*half_w,
    # outer bank tuck = half_w + 2.0 m cleanly buried inside sloped 1.0 m Landscape bank).
    # Each entry: (frac_of_half_w, extra_tuck_m, is_interior_check, is_skirt)
    cross_profile = [
        (-1.00, -tuck_m, False, True),
        (-0.98, 0.0, False, False),
        (-0.80, 0.0, True, False),
        (-0.56, 0.0, True, False),
        (-0.28, 0.0, True, False),
        (0.00, 0.0, True, False),
        (0.28, 0.0, True, False),
        (0.56, 0.0, True, False),
        (0.80, 0.0, True, False),
        (0.98, 0.0, False, False),
        (1.00, tuck_m, False, True),
    ]
    cross_samples = len(cross_profile)

    n_pts = len(dense)
    rows: List[List[bmesh.types.BMVert]] = []
    interior_pokes = 0
    interior_min_clearance_cm = 1e9
    skirt_tucked_count = 0
    skirt_total = 0

    for i, (wx, wy, wz, half_w) in enumerate(dense):
        px = wx - cx
        py = wy - cy
        pz = wz - z_min  # Exact 1:1 vertical meters (zero Z distortion!)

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
        for frac_w, extra_m, is_interior, is_skirt in cross_profile:
            lat_off = frac_w * half_w + extra_m
            vx_w = wx + rx * lat_off
            vy_w = wy + ry * lat_off
            skirt_drop = -0.15 if is_skirt else 0.0
            vz_w = wz + skirt_drop
            tz = sample_terrain_m(terrain_grid, vx_w, vy_w)
            if tz is not None:
                clear_cm = (vz_w - tz) * 100.0
                if is_interior:
                    interior_min_clearance_cm = min(interior_min_clearance_cm, clear_cm)
                    if clear_cm <= 0.0:
                        interior_pokes += 1
                elif is_skirt:
                    skirt_total += 1
                    if tz > vz_w:
                        skirt_tucked_count += 1
            vx_local = px + rx * lat_off
            vy_local = py + ry * lat_off
            vz_local = max(0.0, pz + skirt_drop)
            row.append(bm.verts.new(Vector((vx_local, vy_local, vz_local))))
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

    def water_mask_color(_co_m: Vector, uv: Tuple[float, float], _tag: int):
        # u_norm in [0, 1] across width; R = 0.0 at outer bank edge -> 1.0 in deep center
        u_norm = max(0.0, min(1.0, (uv[0] - 0.01) / 0.98))
        edge_dist = 1.0 - abs(u_norm * 2.0 - 1.0)  # 0 at edge, 1 at center
        # Smoothly ramp R from 0.0 (bank/frost zone) to 1.0 (deep open channel)
        t_bank = max(0.0, min(1.0, (edge_dist - 0.06) / 0.44))
        bank_mask = t_bank * t_bank * (3.0 - 2.0 * t_bank)
        return (bank_mask, uv[1], 0.0, 1.0)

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
    assert tri_count <= 15000, f"SM_StreamRibbon_01 exceeded 15,000 tris: {tri_count}"
    assert interior_pokes == 0, f"SM_StreamRibbon_01 had {interior_pokes} interior terrain pokes!"
    export_ue5_fbx(output_path)


def build_natural_pool(
    vars_cfg: dict,
    terrain_grid: Optional[Tuple[int, List[float]]],
    output_path: Path,
) -> None:
    """Build 100% flat horizontal SM_NaturalPool_01 at local z=2.0 m with buried bank-tuck skirt to z=0.0 m."""
    reset_scene_cm()
    pool_cfg = vars_cfg["naturalPoolMeters"]
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    water_z = float(pool_cfg["waterSurfaceZ"])
    rx_base = float(pool_cfg["radiusX"])
    ry_base = float(pool_cfg["radiusY"])
    rot_rad = math.radians(float(pool_cfg["rotationDeg"]))
    # Note: generate_home_valley.py applies inverse rotation (rxp = dx*cos - dy*sin, ryp = dx*sin + dy*cos)
    # so local -> world rotation is +rot_rad transposed: dx = rxp*cos + ryp*sin, dy = -rxp*sin + ryp*cos
    cr, sr = math.cos(rot_rad), math.sin(rot_rad)

    target_h = 2.0
    tuck_m = 2.5  # Tuck 250 cm horizontally inside sloped pool banks (max radius ~82.5 m <= 85.0 m)

    # Radial fractions: 0.0 -> 1.00 (visible waterline flat at z=2.0m), 1.035 (tucked flat), 1.055 (buried skirt drop to z=0.0m)
    ring_specs = [
        (0.10, target_h),
        (0.22, target_h),
        (0.36, target_h),
        (0.50, target_h),
        (0.64, target_h),
        (0.76, target_h),
        (0.86, target_h),
        (0.93, target_h),
        (0.98, target_h),
        (1.015, target_h),
        (1.035, target_h - 0.15),  # Inside sloped bank
        (1.045, 0.0),              # Buried outer skirt anchoring exact 2.0 m mesh height
    ]
    n_rings = len(ring_specs)
    n_ang = 56  # ~1,300 tris (<= 6,000)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    center_v = bm.verts.new(Vector((0.0, 0.0, target_h)))
    rings: List[List[bmesh.types.BMVert]] = []
    interior_pokes = 0
    min_center_clearance_cm = 1e9

    for t_r, z_local in ring_specs:
        ring = []
        for ia in range(n_ang):
            ang = 2.0 * math.pi * ia / float(n_ang)
            # Identical organic contour function as generate_home_valley.py!
            wobble = 1.0 + 0.05 * math.sin(ang * 3.0 + 0.5) + 0.03 * math.cos(ang * 5.0 - 0.8)
            rx_eff = rx_base * wobble + max(0.0, (t_r - 1.0) * 60.0)
            ry_eff = ry_base * wobble + max(0.0, (t_r - 1.0) * 60.0)
            scale_t = min(t_r, 1.0)
            lx = (rx_base * wobble * scale_t + max(0.0, t_r - 1.0) * (tuck_m / 0.045)) * math.cos(ang)
            ly = (ry_base * wobble * scale_t + max(0.0, t_r - 1.0) * (tuck_m / 0.045)) * math.sin(ang)
            # Rotate into exact world orientation matching generate_home_valley.py
            wx_off = lx * cr + ly * sr
            wy_off = -lx * sr + ly * cr

            # Clamp strictly inside 84.5 m max radius
            rad_xy = math.hypot(wx_off, wy_off)
            if rad_xy > 84.2:
                wx_off *= 84.2 / rad_xy
                wy_off *= 84.2 / rad_xy

            tz = sample_terrain_m(terrain_grid, px0 + wx_off, py0 + wy_off)
            if tz is not None and t_r <= 0.90:
                clear_cm = (water_z - tz) * 100.0
                min_center_clearance_cm = min(min_center_clearance_cm, clear_cm)
                if clear_cm <= 0.0:
                    interior_pokes += 1

            ring.append(bm.verts.new(Vector((wx_off, wy_off, z_local))))
        rings.append(ring)

    # Center fan (+Z normal: center -> ia -> ia_next counter-clockwise)
    for ia in range(n_ang):
        ia_next = (ia + 1) % n_ang
        ang0 = 2.0 * math.pi * ia / float(n_ang)
        ang1 = 2.0 * math.pi * ia_next / float(n_ang)
        r_uv = 0.48 * ring_specs[0][0]
        va, vb, vc = center_v, rings[0][ia], rings[0][ia_next]
        n_c = (vb.co - va.co).cross(vc.co - va.co)
        tri = (va, vb, vc) if n_c.z >= 0.0 else (va, vc, vb)
        f = bm.faces.new(tri)
        f[tag_layer] = 0
        uvs = [
            (0.5, 0.5),
            (0.5 + r_uv * math.cos(ang0), 0.5 + r_uv * math.sin(ang0)),
            (0.5 + r_uv * math.cos(ang1), 0.5 + r_uv * math.sin(ang1)),
        ]
        if n_c.z < 0.0:
            uvs = [uvs[0], uvs[2], uvs[1]]
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv

    # Concentric quads
    for ir in range(n_rings - 1):
        t0 = min(1.0, ring_specs[ir][0] / 1.045)
        t1 = min(1.0, ring_specs[ir + 1][0] / 1.045)
        for ia in range(n_ang):
            ia_next = (ia + 1) % n_ang
            ang0 = 2.0 * math.pi * ia / float(n_ang)
            ang1 = 2.0 * math.pi * ia_next / float(n_ang)
            va, vb, vc, vd = rings[ir][ia], rings[ir + 1][ia], rings[ir + 1][ia_next], rings[ir][ia_next]
            n_c = (vb.co - va.co).cross(vd.co - va.co)
            quad = (va, vb, vc, vd) if n_c.z >= 0.0 else (va, vd, vc, vb)
            uvs = [
                (0.5 + 0.48 * t0 * math.cos(ang0), 0.5 + 0.48 * t0 * math.sin(ang0)),
                (0.5 + 0.48 * t1 * math.cos(ang0), 0.5 + 0.48 * t1 * math.sin(ang0)),
                (0.5 + 0.48 * t1 * math.cos(ang1), 0.5 + 0.48 * t1 * math.sin(ang1)),
                (0.5 + 0.48 * t0 * math.cos(ang1), 0.5 + 0.48 * t0 * math.sin(ang1)),
            ]
            if n_c.z < 0.0:
                uvs = [uvs[0], uvs[3], uvs[2], uvs[1]]
            f = bm.faces.new(quad)
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    def pool_fade_color(_co_m: Vector, uv: Tuple[float, float], _tag: int):
        dist = math.hypot(uv[0] - 0.5, uv[1] - 0.5) / 0.48
        # R = 1.0 in deep center (dist <= 0.58) fading smoothly to 0.0 at shoreline (dist >= 0.94)
        t_shore = max(0.0, min(1.0, (0.94 - dist) / 0.38))
        shore_fade = t_shore * t_shore * (3.0 - 2.0 * t_shore)
        return (shore_fade, 0.5, 0.0, 1.0)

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
    assert tri_count <= 6000, f"SM_NaturalPool_01 exceeded 6,000 tris: {tri_count}"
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
