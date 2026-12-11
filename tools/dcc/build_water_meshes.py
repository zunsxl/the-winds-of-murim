#!/usr/bin/env python3
"""Headless Blender 5.2 generator for v0.1.5 ART-002 full-span meandering water meshes (PD-01, PD-02, DEC-073, DEC-074).

Contract (docs/specs/v0.1.5-technical-spec.md, ART-002, ARCH-003):
  - Staging/Meshes/Water/SM_StreamRibbon_01.fbx:
      <= 24,000 tris, Height 140.0 m +-10% (~140.2 m), Radius <= 1050.0 m,
      binary FBX 7.4+, Z-up, single mesh, single material (Wrap spline UVs), Nanite off, no collision.
      Uncropped full-span [-1260, +585] m meandering channel built directly from shared tools/terrain_spline.py
      (PCHIP-monotone elevations, perturbed wet shoreline half-widths W_L/W_R, curvature-driven point-bars,
      and C1 poly_smin pool confluence) against Staging/Terrain/T_HomeValley_H16.png:
        * Rounded semi-elliptical NE springhead grotto cap tucked 2.5 m inside the +585 m pocket walls
          with zero exposed rectangular edge and zero dry cobble pit.
        * WaterMask.R = smooth shoreline/bank fade (0.0 outer skirt -> 1.0 wet interior & open pool mouths).
        * WaterMask.G = true shallow-to-deep depth against T_HomeValley_H16.png (highlighting shallow 18-55 cm
          inner convex cobble point-bars vs deep 1.95-2.25 m outer cut-banks & thalweg).
        * WaterMask.B = 1.0 on upper NE springhead cascades & narrow riffle constrictions, calming in the pool.
        * 0 interior terrain pokes and 100% in-bounds outer dry-bank skirts tucked >= 200 cm underground.
  - Staging/Meshes/Water/SM_NaturalPool_01.fbx:
      <= 9,000 tris, Height 2.0 m +-10%, Radius <= 92.0 m,
      binary FBX 7.4+, Z-up, single mesh, single material (Clamp flow-aligned UVs), Nanite off, no collision.
      100% flat horizontal visible water plane at local z=2.0 m (world Z=4.000 m) covering all four C1
      poly_smin flared inlet/outlet delta mouths seamlessly with >= 250 cm horizontal underground bank skirt
      tuck (reaching local z=0.0 m on dry banks, dipping -0.18 m beneath SM_StreamRibbon_01 in open throats)
      and 0 interior terrain pokes.
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
for _p in (SCRIPT_DIR, SCRIPT_DIR.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from common_fbx import export_ue5_fbx, finalize_render_mesh, parse_script_args, reset_scene_cm
from terrain_spline import (
    DEFAULT_CURVATURE_REF_RADIUS_M,
    DEFAULT_KS_MIN_M,
    DEFAULT_SPRINGHEAD_LATERAL_EXTRA_M,
    DEFAULT_SPRINGHEAD_UPSTREAM_SEMI_M,
    catmull_rom_samples,
    evaluate_perturbed_channel,
    evaluate_pool_confluence_sdf,
    pool_norm_radius,
    smoothstep as smoothstep_f,
    springhead_pocket_norm_radius,
)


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


def compute_stream_pivot(vars_cfg: dict) -> Tuple[float, float, float]:
    """Uncropped full-span [-1260, +585] m pivot matching render_contact_sheets.py & assemble_home_valley.py 1:1."""
    pool_cfg = vars_cfg["naturalPoolMeters"]
    ref_dense = catmull_rom_samples(
        vars_cfg["streamWaypointsMeters"],
        samples_per_seg=18,
        pool_cfg=pool_cfg,
        monotone_z=True,
    )
    cx = 0.5 * (min(p[0] for p in ref_dense) + max(p[0] for p in ref_dense))
    cy = 0.5 * (min(p[1] for p in ref_dense) + max(p[1] for p in ref_dense))
    z_min = min(p[2] for p in ref_dense)
    return cx, cy, z_min


def compute_flared_pool_profile(
    channel: Sequence[Mapping[str, float]],
    pool_cfg: Mapping[str, float],
    n_ang: int = 96,
    tuck_m: float = 2.5,
    max_outer_radius_m: float = 91.5,
) -> Tuple[List[float], List[bool]]:
    """Trace exact C1 poly_smin Natural Pool flared shoreline radius r_vis(ang) around pool center.

    Returns (r_vis_list, is_open_throat_list) of length n_ang:
      - Along dry shorelines & all 4 flared poly_smin delta corners: r_vis tracks exact d_water == 0.0
        (capped safely at max_outer_radius_m - tuck_m so the +2.5 m buried skirt stays <= 91.5 m <= 92.0 m).
      - Along open stream inlet/outlet throats (where d_water < 0 past max_vis_r): caps smoothly at max_vis_r
        so SM_NaturalPool_01 and coplanar 4.000 m SM_StreamRibbon_01 overlap cleanly with zero gap or V-cusp.
    """
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    k_smin = float(pool_cfg.get("confluenceSminRadiusM", DEFAULT_KS_MIN_M))
    max_vis_r = max_outer_radius_m - tuck_m  # 89.0 m visible shoreline + 2.5 m tuck = 91.5 m <= 92.0 m

    # Restrict channel segment search to pool neighborhood for fast exact SDF tracing
    local_ch = [s for s in channel if math.hypot(s["x"] - px0, s["y"] - py0) <= 220.0]
    if len(local_ch) < 2:
        local_ch = list(channel)

    raw_r: List[float] = []
    open_throat: List[bool] = []
    for ia in range(n_ang):
        ang = 2.0 * math.pi * ia / float(n_ang)
        ca, sa = math.cos(ang), math.sin(ang)

        # Coarse scan along ray in 1.0 m steps from 36 m to max_vis_r to locate d_water == 0 crossing
        r_prev = 36.0
        dw_prev = evaluate_pool_confluence_sdf(
            px0 + r_prev * ca,
            py0 + r_prev * sa,
            local_ch,
            pool_cfg,
            k_smin=k_smin,
            springhead_pocket=False,
        )["d_water"]

        crossed = False
        r_hit = max_vis_r
        r_cur = r_prev
        while r_cur < max_vis_r:
            r_next = min(max_vis_r, r_cur + 1.0)
            dw_next = evaluate_pool_confluence_sdf(
                px0 + r_next * ca,
                py0 + r_next * sa,
                local_ch,
                pool_cfg,
                k_smin=k_smin,
                springhead_pocket=False,
            )["d_water"]
            if dw_prev <= 0.0 and dw_next > 0.0:
                # Bisect to < 1 cm accuracy
                lo, hi = r_cur, r_next
                for _ in range(10):
                    mid = 0.5 * (lo + hi)
                    dw_m = evaluate_pool_confluence_sdf(
                        px0 + mid * ca,
                        py0 + mid * sa,
                        local_ch,
                        pool_cfg,
                        k_smin=k_smin,
                        springhead_pocket=False,
                    )["d_water"]
                    if dw_m <= 0.0:
                        lo = mid
                    else:
                        hi = mid
                r_hit = 0.5 * (lo + hi)
                crossed = True
                break
            r_cur = r_next
            dw_prev = dw_next

        raw_r.append(r_hit)
        open_throat.append(not crossed)

    # Gentle cyclic smoothing (only widening/smoothing transitions into capped throats, never shrinking dry shore!)
    smooth_r = list(raw_r)
    for _ in range(2):
        nxt = list(smooth_r)
        for ia in range(n_ang):
            im1 = (ia - 1) % n_ang
            ip1 = (ia + 1) % n_ang
            avg = 0.25 * smooth_r[im1] + 0.50 * smooth_r[ia] + 0.25 * smooth_r[ip1]
            # Never shrink below raw flared shoreline on dry banks (prevents exposing dry cobble gaps)
            nxt[ia] = max(raw_r[ia], avg) if not open_throat[ia] else min(max_vis_r, avg)
        smooth_r = nxt

    return smooth_r, open_throat


def sample_flared_pool_radius(r_table: Sequence[float], angle_rad: float) -> float:
    """Linearly interpolate flared Natural Pool visible radius at any polar angle."""
    n = len(r_table)
    wrapped = angle_rad % (2.0 * math.pi)
    f_idx = wrapped / (2.0 * math.pi) * float(n)
    i0 = int(f_idx) % n
    i1 = (i0 + 1) % n
    t = f_idx - math.floor(f_idx)
    return r_table[i0] * (1.0 - t) + r_table[i1] * t


def _springhead_rim_point(
    ang_rad: float,
    sx0: float,
    sy0: float,
    up_semi: float,
    lat_semi: float,
    cap_tuck_m: float,
) -> Tuple[float, float]:
    """Point on the closed semi-elliptical NE springhead grotto rim tucked cap_tuck_m beyond d_spring_norm=1."""
    ca = math.cos(ang_rad)
    sa = math.sin(ang_rad)
    ax = (up_semi + cap_tuck_m) if ca >= 0.0 else (lat_semi + cap_tuck_m)
    by = lat_semi + cap_tuck_m
    return sx0 + ax * ca, sy0 + by * sa


def build_stream_ribbon(
    vars_cfg: dict,
    terrain_grid: Optional[Tuple[int, List[float]]],
    output_path: Path,
    flared_pool_r: Optional[Sequence[float]] = None,
) -> None:
    """Build uncropped full-span [-1260, +585] m SM_StreamRibbon_01 with NE grotto cap & C1 pool overlap."""
    reset_scene_cm()
    raw_wps = vars_cfg["streamWaypointsMeters"]
    pool_cfg = vars_cfg["naturalPoolMeters"]
    trough_cfg = vars_cfg.get("streamTroughMeters", {})
    spring_cfg = vars_cfg.get("springheadGrottoMeters", {})
    pool_water_z = float(pool_cfg["waterSurfaceZ"])
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    k_smin = float(pool_cfg.get("confluenceSminRadiusM", DEFAULT_KS_MIN_M))
    half_ext_m = float(vars_cfg.get("landscapeHalfExtentCm", 126000.0)) / 100.0
    seed = int(vars_cfg.get("seed", 20260101))
    r_ref_m = float(trough_cfg.get("curvatureRefRadiusM", DEFAULT_CURVATURE_REF_RADIUS_M))

    cx, cy, z_min = compute_stream_pivot(vars_cfg)

    # Full-span uncropped meandering channel with Fritsch-Carlson PCHIP monotone Z(s) & perturbed W_L/W_R
    channel = evaluate_perturbed_channel(
        raw_wps,
        samples_per_seg=28,
        pool_cfg=pool_cfg,
        seed=seed,
        r_ref_m=r_ref_m,
    )
    if flared_pool_r is None:
        flared_pool_r, _ = compute_flared_pool_profile(channel, pool_cfg)

    tuck_m = max(2.2, float(trough_cfg.get("bankSkirtTuckM", 2.0)) + 0.25)
    cap_tuck_m = 2.5  # Contract: NE springhead cap tucked 2.5 m inside the +585 m grotto pocket walls
    sx0 = float(spring_cfg.get("centerX", channel[0]["x"]))
    sy0 = float(spring_cfg.get("centerY", channel[0]["y"]))
    spring_z = float(spring_cfg.get("waterSurfaceZ", channel[0]["z"]))
    w0 = float(channel[0]["base_half_w"])
    up_semi = float(spring_cfg.get("upstreamSemiAxisM", DEFAULT_SPRINGHEAD_UPSTREAM_SEMI_M))
    lat_semi = max(w0 + float(spring_cfg.get("lateralExtraM", DEFAULT_SPRINGHEAD_LATERAL_EXTRA_M)), 1.0)

    # Precompute local downstream bed slope |dZ/ds| per channel sample for cascade & riffle WaterMask.B
    n_ch = len(channel)
    local_slopes: List[float] = []
    for i in range(n_ch):
        i0 = max(0, i - 1)
        i1 = min(n_ch - 1, i + 1)
        ds = max(channel[i1]["s"] - channel[i0]["s"], 1e-3)
        local_slopes.append(max(0.0, (channel[i0]["z"] - channel[i1]["z"]) / ds))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 17 cross samples: perturbed wet half-width W_L (frac < 0) / W_R (frac >= 0) + >= 200 cm outer bank skirts
    # Each entry: (frac_of_half_w, extra_tuck_m, is_interior_check, is_skirt)
    cross_profile = [
        (-1.00, -tuck_m, False, True),
        (-0.98,  0.0,    False, False),
        (-0.92,  0.0,    False, False),
        (-0.84,  0.0,    False, False),
        (-0.75,  0.0,    True,  False),
        (-0.62,  0.0,    True,  False),
        (-0.46,  0.0,    True,  False),
        (-0.25,  0.0,    True,  False),
        ( 0.00,  0.0,    True,  False),
        ( 0.25,  0.0,    True,  False),
        ( 0.46,  0.0,    True,  False),
        ( 0.62,  0.0,    True,  False),
        ( 0.75,  0.0,    True,  False),
        ( 0.84,  0.0,    False, False),
        ( 0.92,  0.0,    False, False),
        ( 0.98,  0.0,    False, False),
        ( 1.00,  tuck_m, False, True),
    ]
    cross_samples = len(cross_profile)

    # Row-0 cross-section XY coordinates: smoothly follow the NE springhead grotto pocket width on both sides
    # so the transition from the semi-elliptical cap into row 0..5 has zero diagonal crease or width jump!
    ch0 = channel[0]
    row0_pts: List[Tuple[float, float]] = []
    for j, (frac_w, extra_m, _is_int, _is_skirt) in enumerate(cross_profile):
        # At row 0, the right side (+R) opens into the +X semi-elliptical pocket (radius ~7.2 m along +R);
        # match the inner wet width smoothly to the pocket shoreline so j=15 sits right at the rock wall!
        w_side = (ch0["w_right"] + 2.6) if frac_w >= 0.0 else (ch0["w_left"] + 0.6)
        extra_eff = extra_m
        if extra_m > 0.0:
            extra_eff = max(extra_m, 2.5)
        elif extra_m < 0.0:
            extra_eff = min(extra_m, -2.5)
        lat_off = frac_w * w_side + extra_eff
        row0_pts.append((ch0["x"] + ch0["rx"] * lat_off, ch0["y"] + ch0["ry"] * lat_off))

    ang_l = math.atan2(row0_pts[0][1] - sy0, row0_pts[0][0] - sx0)
    ang_r = math.atan2(row0_pts[-1][1] - sy0, row0_pts[-1][0] - sx0)
    if ang_l <= ang_r:
        ang_l += 2.0 * math.pi

    # Build 6 curved NE springhead grotto cap rows upstream of row 0 (t_cap = 1.0 buried rim -> 0.16 interior)
    cap_t_levels = [1.00, 0.86, 0.70, 0.52, 0.34, 0.16]
    cap_rim_pts = [
        _springhead_rim_point(
            ang_l + (ang_r - ang_l) * (j / float(cross_samples - 1)),
            sx0,
            sy0,
            up_semi,
            lat_semi,
            cap_tuck_m,
        )
        for j in range(cross_samples)
    ]

    rows: List[List[bmesh.types.BMVert]] = []
    row_s_vals: List[float] = []
    vert_meta: Dict[Tuple[int, int, int], Tuple[float, float, float, float, float, bool]] = {}

    interior_pokes = 0
    interior_min_clearance_cm = 1e9
    skirt_tucked_count = 0
    skirt_total = 0
    cap_rim_tucked = 0
    cap_rim_total = 0

    # Restrict local channel list for fast SDF lookups near endpoints and pool
    def _quant_key(x_m: float, y_m: float, z_m: float) -> Tuple[int, int, int]:
        return (int(round(x_m * 100.0)), int(round(y_m * 100.0)), int(round(z_m * 100.0)))

    # 1. Prepend NE Springhead Grotto Cap rows (tucked 2.5 m inside the +585 m pocket walls)
    for t_cap in cap_t_levels:
        is_outer_cap_row = t_cap >= 0.99
        row_s_vals.append(-t_cap * (up_semi + cap_tuck_m))
        row: List[bmesh.types.BMVert] = []
        for j, (_frac_w, _extra_m, is_interior, is_skirt) in enumerate(cross_profile):
            rx0, ry0 = row0_pts[j]
            rx1, ry1 = cap_rim_pts[j]
            # Slight radial ease keeps inner cap quads well-proportioned and convex
            vx_w = rx0 + (rx1 - rx0) * t_cap
            vy_w = ry0 + (ry1 - ry0) * t_cap
            d_sp = springhead_pocket_norm_radius(vx_w, vy_w, sx0, sy0, w0, up_semi, lat_semi - w0)
            skirt_here = is_outer_cap_row or (is_skirt and d_sp >= 1.02)
            vz_surf = spring_z
            vz_w = vz_surf - (0.15 if skirt_here else 0.0)
            tz = sample_terrain_m(terrain_grid, vx_w, vy_w, half_ext_m)
            if tz is not None:
                clear_cm = (vz_w - tz) * 100.0
                if (not skirt_here) and is_interior and d_sp <= 0.85:
                    interior_min_clearance_cm = min(interior_min_clearance_cm, clear_cm)
                    if clear_cm <= 0.0:
                        interior_pokes += 1
                if is_outer_cap_row:
                    cap_rim_total += 1
                    if tz > vz_w:
                        cap_rim_tucked += 1
                elif is_skirt and d_sp > 1.05:
                    skirt_total += 1
                    if tz > vz_w:
                        skirt_tucked_count += 1

            vx_local = vx_w - cx
            vy_local = vy_w - cy
            vz_local = max(0.0, vz_w - z_min)
            v = bm.verts.new(Vector((vx_local, vy_local, vz_local)))
            # Approximate signed distance to pocket shoreline for smooth WaterMask.R & cascade WaterMask.B = 1.0
            d_cap_signed = (d_sp - 1.0) * lat_semi
            vert_meta[_quant_key(vx_local, vy_local, vz_local)] = (
                vz_surf,
                d_cap_signed,
                0.0,  # s = 0 (springhead cascade)
                0.20,  # steep springhead cascade slope
                -0.15,  # narrow springhead throat
                True,
            )
            row.append(v)
        rows.append(row)

    # 2. Main uncropped [-1260, +585] m meandering channel rows
    for i, sample in enumerate(channel):
        wx = sample["x"]
        wy = sample["y"]
        wz = sample["z"]
        s_m = sample["s"]
        rx = sample["rx"]
        ry = sample["ry"]
        w_left = sample["w_left"]
        w_right = sample["w_right"]
        dw_mean = 0.5 * (sample["delta_w_left"] + sample["delta_w_right"])
        slope_here = local_slopes[i]

        # Smoothly narrow the submerged ribbon slightly inside the Natural Pool interior so it tucks cleanly under SM_NaturalPool_01
        pr_center = pool_norm_radius(wx, wy, pool_cfg)
        in_pool_t = 1.0 - smoothstep_f(0.88, 1.15, pr_center)
        pool_narrow = 1.0 - 0.25 * in_pool_t

        # Near row 0..6, smoothly release the NE grotto pocket right/left widening back to normal perturbed channel width
        grotto_skirt_blend = 1.0 - smoothstep_f(0.0, 6.0, float(i))

        row_s_vals.append(s_m)
        row = []
        for j, (frac_w, extra_m, is_interior, is_skirt) in enumerate(cross_profile):
            w_raw_side = (w_right + 2.6 * grotto_skirt_blend) if frac_w >= 0.0 else (w_left + 0.6 * grotto_skirt_blend)
            w_side = w_raw_side * pool_narrow
            extra_eff = extra_m
            if extra_m > 0.0:
                extra_eff = extra_m + (2.5 - extra_m) * grotto_skirt_blend
            elif extra_m < 0.0:
                extra_eff = extra_m + (-2.5 - extra_m) * grotto_skirt_blend

            lat_off = frac_w * w_side + extra_eff
            vx_w = wx + rx * lat_off
            vy_w = wy + ry * lat_off

            # Coplanar 4.000 m leveling and smooth -0.22 m submersion underneath flared SM_NaturalPool_01
            pr_v = pool_norm_radius(vx_w, vy_w, pool_cfg)
            v_level_w = 1.0 - smoothstep_f(1.05, 1.50, pr_v)
            vz_surf = wz * (1.0 - v_level_w) + pool_water_z * v_level_w

            dx_p = vx_w - px0
            dy_p = vy_w - py0
            r_p = math.hypot(dx_p, dy_p)
            r_vis_p = sample_flared_pool_radius(flared_pool_r, math.atan2(dy_p, dx_p))
            t_pool = r_p / max(r_vis_p, 1.0)
            # Submerge -0.22 m cleanly beneath SM_NaturalPool_01 inside t_pool <= 0.96, rising to 0.0 by t_pool = 1.01
            pool_submerge = -0.22 * (1.0 - smoothstep_f(0.92, 1.01, t_pool))
            skirt_drop = -0.15 if is_skirt else 0.0
            vz_w = vz_surf + pool_submerge + skirt_drop

            # Approximate signed shoreline distance (negative = wet interior, positive = buried bank)
            d_s_local = abs(lat_off) - (w_right if frac_w >= 0.0 else w_left)
            d_p_local = (pr_v - 1.0) * float(pool_cfg.get("meanRadiusM", 65.5))
            h_s = max(0.0, min(1.0, 0.5 + (d_p_local - d_s_local) / (2.0 * k_smin)))
            d_water_est = d_p_local * (1.0 - h_s) + d_s_local * h_s - k_smin * h_s * (1.0 - h_s)

            in_terrain_bounds = (-half_ext_m <= vx_w <= half_ext_m) and (-half_ext_m <= vy_w <= half_ext_m)
            tz = sample_terrain_m(terrain_grid, vx_w, vy_w, half_ext_m) if in_terrain_bounds else None
            if tz is not None:
                clear_cm = (vz_w - tz) * 100.0
                if is_interior:
                    interior_min_clearance_cm = min(interior_min_clearance_cm, clear_cm)
                    if clear_cm <= 0.0:
                        interior_pokes += 1
                elif is_skirt and t_pool >= 1.12 and d_water_est > 0.5:
                    skirt_total += 1
                    if tz > vz_w:
                        skirt_tucked_count += 1

            vx_local = vx_w - cx
            vy_local = vy_w - cy
            vz_local = max(0.0, vz_w - z_min)
            v = bm.verts.new(Vector((vx_local, vy_local, vz_local)))
            vert_meta[_quant_key(vx_local, vy_local, vz_local)] = (
                vz_surf,
                d_water_est,
                s_m,
                slope_here,
                dw_mean,
                False,
            )
            row.append(v)
        rows.append(row)

    # Wrap spline UVs: U across channel width [0.01, 0.99], V along cumulative arc-length (1 tile per 24 m)
    n_rows = len(rows)
    u_fracs = [0.01 + 0.98 * (j / float(cross_samples - 1)) for j in range(cross_samples)]
    uv_v_scale = 1.0 / 24.0
    for i in range(n_rows - 1):
        v0 = row_s_vals[i] * uv_v_scale
        v1 = row_s_vals[i + 1] * uv_v_scale
        for j in range(cross_samples - 1):
            u0 = u_fracs[j]
            u1 = u_fracs[j + 1]
            va, vb, vc, vd = rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]
            n_check = (vb.co - va.co).cross(vd.co - va.co)
            quad = (va, vb, vc, vd) if n_check.z >= 0.0 else (va, vd, vc, vb)
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)] if n_check.z >= 0.0 else [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
            f = bm.faces.new(quad)
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    # ART-002 v0.1.5 WaterMask encoding:
    #   R = smooth bank/shoreline tuck fade (0.0 buried outer skirt -> 1.0 wet interior & open pool mouths)
    #   G = true shallow-to-deep depth against T_HomeValley_H16.png (0.0 shallow cobble point-bar -> 1.0 deep 2.0 m thalweg)
    #   B = cascade/riffle whitewater & wake weight (1.0 on upper NE springhead cascades & narrow riffle constrictions,
    #       calming in the Natural Pool basin)
    def water_mask_color(co_m: Vector, uv: Tuple[float, float], _tag: int):
        wx_w = cx + co_m.x
        wy_w = cy + co_m.y
        meta = vert_meta.get(_quant_key(co_m.x, co_m.y, co_m.z))
        if meta is not None:
            vz_surf, d_water_est, s_m, slope_here, dw_mean, is_cap = meta
        else:
            vz_surf = z_min + co_m.z
            d_water_est = -1.0
            s_m = 500.0
            slope_here = 0.01
            dw_mean = 0.0
            is_cap = False

        # R: bank tuck fade from signed shoreline distance (0 at buried outer skirt, 1 across wet interior)
        u_norm = max(0.0, min(1.0, (uv[0] - 0.01) / 0.98))
        edge_dist = 1.0 - abs(u_norm * 2.0 - 1.0)
        t_bank_uv = smoothstep_f(0.04, 0.40, edge_dist)
        t_bank_sdf = smoothstep_f(-1.2, 2.8, -d_water_est)
        t_bank = max(t_bank_uv * 0.35, t_bank_sdf) if is_cap else min(1.0, max(t_bank_sdf, t_bank_uv * 0.85))
        if d_water_est > 1.2:
            t_bank *= 1.0 - smoothstep_f(1.2, 2.4, d_water_est)

        # G: true terrain-relative water depth (clearly separates 18-55 cm inner point-bars from 2.0 m thalweg,
        #    smoothly harmonizing depth divisor 2.0 -> 2.45 m across the Natural Pool throat for zero handoff seam!)
        pr_v = pool_norm_radius(wx_w, wy_w, pool_cfg)
        pool_depth_blend = 1.0 - smoothstep_f(1.05, 1.55, pr_v)
        depth_norm_div = 2.0 * (1.0 - pool_depth_blend) + float(pool_cfg.get("bedDepth", 2.45)) * pool_depth_blend
        in_bounds = (-half_ext_m <= wx_w <= half_ext_m) and (-half_ext_m <= wy_w <= half_ext_m)
        tz = sample_terrain_m(terrain_grid, wx_w, wy_w, half_ext_m) if in_bounds else None
        if tz is not None:
            depth_01 = max(0.0, min(1.0, (vz_surf - tz) / depth_norm_div))
        else:
            depth_01 = smoothstep_f(0.08, 0.55, edge_dist)

        # B: 1.0 on upper NE springhead cascades & narrow riffle constrictions; calm in Natural Pool
        pool_calm = 1.0 - smoothstep_f(0.85, 1.45, pr_v)

        # Upper springhead grotto & steep mountain brook cascade (X >= +280 m / Z >= 42 m / s <= 420 m)
        cascade_w = max(
            1.0 if is_cap else 0.0,
            smoothstep_f(32.0, 58.0, vz_surf),
            smoothstep_f(0.06, 0.14, slope_here),
        )
        # Narrow riffle constrictions along mid/lower meandering channel (negative width modulation + shallow bars)
        constrict_w = smoothstep_f(-0.04, -0.18, dw_mean)
        riffle_tex = 0.5 + 0.5 * math.sin(s_m * 0.075 + 0.6)
        mid_riffle = (0.28 + 0.52 * constrict_w + 0.24 * constrict_w * riffle_tex + 0.22 * smoothstep_f(0.012, 0.055, slope_here))

        raw_b = max(cascade_w, mid_riffle) * (1.0 - 0.78 * pool_calm)
        # Keep WaterMask.B = 1.0 across wet upper springhead cascades & peak riffle constrictions
        interior_gate = smoothstep_f(0.05, 0.30, t_bank)
        wake_b = max(0.0, min(1.0, raw_b * interior_gate))
        if (is_cap or vz_surf >= 58.0) and t_bank >= 0.30:
            wake_b = 1.0
        elif constrict_w >= 0.75 and t_bank >= 0.45 and pool_calm < 0.2:
            wake_b = 1.0

        return (t_bank, depth_01, wake_b, 1.0)

    obj = finalize_render_mesh(
        bm,
        "SM_StreamRibbon_01",
        "M_MurimWater",
        color_attr_name="WaterMask",
        color_fn=water_mask_color,
        wrap_slots=[0],
    )
    mesh = obj.data
    tri_count = len(mesh.polygons)
    verts_m = [(v.co.x / 100.0, v.co.y / 100.0, v.co.z / 100.0) for v in mesh.vertices]
    min_z_m = min(v[2] for v in verts_m)
    max_z_m = max(v[2] for v in verts_m)
    max_rad_m = max(math.hypot(v[0], v[1]) for v in verts_m)
    min_x_w = cx + min(v[0] for v in verts_m)
    max_x_w = cx + max(v[0] for v in verts_m)

    # Verify WaterMask.B reaches 1.0 on upper springhead cascades & riffle constrictions
    cattr = mesh.color_attributes["WaterMask"]
    max_b = max(float(c.color[2]) for c in cattr.data)

    print(
        f"[ART-002] SM_StreamRibbon_01: {tri_count} tris, height={max_z_m:.2f} m (min_z={min_z_m:.3f} m), "
        f"radius={max_rad_m:.2f} m, world_X=[{min_x_w:.1f}, {max_x_w:.1f}] m, "
        f"pivot=({cx:.1f}, {cy:.1f}, {z_min:.2f}) m, "
        f"interior_pokes={interior_pokes}, min_interior_clearance={interior_min_clearance_cm:.1f} cm, "
        f"skirts_tucked={skirt_tucked_count}/{skirt_total}, cap_rim_tucked={cap_rim_tucked}/{cap_rim_total}, "
        f"WaterMask.B_max={max_b:.3f}"
    )
    assert tri_count <= 24000, f"SM_StreamRibbon_01 exceeded 24,000 tris: {tri_count}"
    assert 126.0 <= max_z_m <= 154.0, f"SM_StreamRibbon_01 height {max_z_m:.2f} m outside 140.0 m +-10%"
    assert max_rad_m <= 1050.0, f"SM_StreamRibbon_01 radius {max_rad_m:.2f} m exceeds <= 1050.0 m"
    assert interior_pokes == 0, f"SM_StreamRibbon_01 had {interior_pokes} interior terrain pokes!"
    assert skirt_total > 0 and skirt_tucked_count == skirt_total, (
        f"SM_StreamRibbon_01 outer bank skirts not 100% underground: {skirt_tucked_count}/{skirt_total}"
    )
    assert cap_rim_total > 0 and cap_rim_tucked == cap_rim_total, (
        f"SM_StreamRibbon_01 NE springhead cap rim not 100% tucked underground: {cap_rim_tucked}/{cap_rim_total}"
    )
    assert max_b >= 0.99, f"SM_StreamRibbon_01 WaterMask.B failed to reach 1.0 on cascades/riffles (max={max_b:.3f})"
    export_ue5_fbx(output_path)


def build_natural_pool(
    vars_cfg: dict,
    terrain_grid: Optional[Tuple[int, List[float]]],
    output_path: Path,
    channel: Optional[Sequence[Mapping[str, float]]] = None,
    flared_pool_r: Optional[Sequence[float]] = None,
    open_throats: Optional[Sequence[bool]] = None,
) -> None:
    """Build 100% flat horizontal SM_NaturalPool_01 covering C1 poly_smin flared mouths with >= 250 cm skirt tuck."""
    reset_scene_cm()
    pool_cfg = vars_cfg["naturalPoolMeters"]
    trough_cfg = vars_cfg.get("streamTroughMeters", {})
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    water_z = float(pool_cfg["waterSurfaceZ"])
    k_smin = float(pool_cfg.get("confluenceSminRadiusM", DEFAULT_KS_MIN_M))
    half_ext_m = float(vars_cfg.get("landscapeHalfExtentCm", 126000.0)) / 100.0
    seed = int(vars_cfg.get("seed", 20260101))
    r_ref_m = float(trough_cfg.get("curvatureRefRadiusM", DEFAULT_CURVATURE_REF_RADIUS_M))

    if channel is None:
        channel = evaluate_perturbed_channel(
            vars_cfg["streamWaypointsMeters"],
            samples_per_seg=28,
            pool_cfg=pool_cfg,
            seed=seed,
            r_ref_m=r_ref_m,
        )

    n_ang = 96  # ~2,592 tris (<= 9,000), crisp C1 curvature around all four flared poly_smin delta mouths
    target_h = 2.0
    tuck_m = 2.5  # Contract: >= 250 cm horizontal underground bank skirt tuck
    max_outer_radius_m = 91.5  # Strictly <= 92.0 m contract ceiling

    if flared_pool_r is None or open_throats is None:
        flared_pool_r, open_throats = compute_flared_pool_profile(
            channel,
            pool_cfg,
            n_ang=n_ang,
            tuck_m=tuck_m,
            max_outer_radius_m=max_outer_radius_m,
        )
    else:
        n_ang = len(flared_pool_r)

    # Restrict channel segment search to pool neighborhood for exact WaterMask SDF evaluation
    local_ch = [s for s in channel if math.hypot(s["x"] - px0, s["y"] - py0) <= 220.0]
    if len(local_ch) < 2:
        local_ch = list(channel)

    # Stream flow tangent direction through Natural Pool (NE inlet -> SW outlet) from v0.1.5 waypoints:
    # (-254, 168) -> (-340, 210) -> (-430, 232) => vector (-176, +64) normalized
    flow_len = math.hypot(-176.0, 64.0)
    flow_fx, flow_fy = -176.0 / flow_len, 64.0 / flow_len
    flow_rx, flow_ry = -flow_fy, flow_fx

    # Concentric rings: flat at local z=2.0 m (world Z=4.000 m) out to t_r=1.000 (exact flared d_water=0 shoreline),
    # then +250 cm buried outer skirt (t_r > 1.0 -> r_vis + tuck_m) dropping cleanly underground to z=0.0 m on dry banks
    # and gently dipping -0.18 m beneath coplanar SM_StreamRibbon_01 across open inlet/outlet throats!
    ring_specs = [
        (0.10, 0.0, target_h),
        (0.22, 0.0, target_h),
        (0.36, 0.0, target_h),
        (0.50, 0.0, target_h),
        (0.64, 0.0, target_h),
        (0.76, 0.0, target_h),
        (0.84, 0.0, target_h),
        (0.90, 0.0, target_h),
        (0.95, 0.0, target_h),
        (0.985, 0.0, target_h),
        (1.000, 0.0, target_h),
        (1.000, 0.90, target_h - 0.06),   # Smoothly crosses waterline into bank / starts dip in open throat
        (1.000, 1.80, target_h - 0.22),   # Buried inside dry bank / cleanly tucked under stream in open throat
        (1.000, tuck_m, 0.0),             # >= 250 cm outer dry-bank skirt anchoring exact 2.0 m mesh height
    ]
    n_rings = len(ring_specs)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    def pool_flow_uv(wx_off: float, wy_off: float) -> Tuple[float, float]:
        # Flow-aligned UV0 strictly within [0.01, 0.99] (Clamp contract)
        u_proj = (wx_off * flow_rx + wy_off * flow_ry) / 94.0
        v_proj = (wx_off * flow_fx + wy_off * flow_fy) / 94.0
        u = max(0.01, min(0.99, 0.5 + 0.48 * u_proj))
        v = max(0.01, min(0.99, 0.5 + 0.48 * v_proj))
        return (u, v)

    center_v = bm.verts.new(Vector((0.0, 0.0, target_h)))
    rings: List[List[bmesh.types.BMVert]] = []
    interior_pokes = 0
    min_center_clearance_cm = 1e9
    dry_skirts_tucked = 0
    dry_skirts_total = 0

    for r_frac, extra_r_m, z_local in ring_specs:
        ring = []
        for ia in range(n_ang):
            ang = 2.0 * math.pi * ia / float(n_ang)
            r_vis = flared_pool_r[ia]
            rad = min(max_outer_radius_m, r_vis * r_frac + extra_r_m)
            wx_off = rad * math.cos(ang)
            wy_off = rad * math.sin(ang)

            # In open stream throats (where d_water < 0 at the outer ring), dip gently -0.18 m beneath
            # coplanar 4.000 m SM_StreamRibbon_01 instead of dropping -2.0 m into the open riverbed!
            z_eff = z_local
            if extra_r_m > 0.0:
                sdf = evaluate_pool_confluence_sdf(
                    px0 + wx_off,
                    py0 + wy_off,
                    local_ch,
                    pool_cfg,
                    k_smin=k_smin,
                    springhead_pocket=False,
                )
                if sdf["d_water"] < 0.0 or open_throats[ia]:
                    t_dip = extra_r_m / max(tuck_m, 1e-3)
                    z_eff = target_h - 0.18 * t_dip
                elif extra_r_m >= tuck_m - 1e-3:
                    tz_sk = sample_terrain_m(terrain_grid, px0 + wx_off, py0 + wy_off, half_ext_m)
                    if tz_sk is not None:
                        dry_skirts_total += 1
                        if tz_sk > (water_z - target_h + z_eff):
                            dry_skirts_tucked += 1

            tz = sample_terrain_m(terrain_grid, px0 + wx_off, py0 + wy_off, half_ext_m)
            if tz is not None and r_frac <= 0.90 and extra_r_m == 0.0:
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
        # ART-002 v0.1.5 WaterMask encoding for Natural Pool (unified with C1 poly_smin d_water):
        #   R = bank fade (1.0 in deep center & BOTH open flared stream mouths -> 0.0 at dry outer banks)
        #   G = true basin depth against T_HomeValley_H16.png (0.0 shallow cobble/aquatic shelf -> 1.0 deep 2.45 m center)
        #   B = NE inlet current wake plume tapering smoothly into calm pool margins
        wx_w = px0 + co_m.x
        wy_w = py0 + co_m.y
        sdf = evaluate_pool_confluence_sdf(
            wx_w,
            wy_w,
            local_ch,
            pool_cfg,
            k_smin=k_smin,
            springhead_pocket=False,
        )
        shore_fade = smoothstep_f(-1.2, 3.2, -sdf["d_water"])

        tz = sample_terrain_m(terrain_grid, wx_w, wy_w, half_ext_m)
        if tz is not None:
            depth_01 = max(0.0, min(1.0, (water_z - tz) / float(pool_cfg.get("bedDepth", 2.45))))
        else:
            depth_01 = max(0.0, min(1.0, 1.0 - smoothstep_f(0.55, 0.99, sdf["pool_r"])))

        # Soft NE inlet current plume near (-264, +174) tapering into calm pool
        inlet_d = math.hypot(wx_w - (-264.0), wy_w - 174.0)
        inlet_foam = (1.0 - smoothstep_f(14.0, 56.0, inlet_d)) * shore_fade * 0.72
        return (shore_fade, depth_01, inlet_foam, 1.0)

    obj = finalize_render_mesh(
        bm,
        "SM_NaturalPool_01",
        "M_MurimWater",
        color_attr_name="WaterMask",
        color_fn=pool_fade_color,
    )
    mesh = obj.data
    tri_count = len(mesh.polygons)
    verts_m = [(v.co.x / 100.0, v.co.y / 100.0, v.co.z / 100.0) for v in mesh.vertices]
    min_z_m = min(v[2] for v in verts_m)
    max_z_m = max(v[2] for v in verts_m)
    max_rad_m = max(math.hypot(v[0], v[1]) for v in verts_m)
    print(
        f"[ART-002] SM_NaturalPool_01: {tri_count} tris, height={max_z_m:.2f} m (min_z={min_z_m:.3f} m), "
        f"radius={max_rad_m:.2f} m, world_pivot=({px0:.1f}, {py0:.1f}, {water_z - target_h:.2f}) m, "
        f"interior_pokes={interior_pokes}, min_interior_clearance={min_center_clearance_cm:.1f} cm, "
        f"dry_skirts_tucked={dry_skirts_tucked}/{dry_skirts_total}"
    )
    assert tri_count <= 9000, f"SM_NaturalPool_01 exceeded 9,000 tris: {tri_count}"
    assert 1.80 <= max_z_m <= 2.20, f"SM_NaturalPool_01 height {max_z_m:.2f} m outside 2.0 m +-10%"
    assert max_rad_m <= 92.0, f"SM_NaturalPool_01 radius {max_rad_m:.2f} m exceeds <= 92.0 m"
    assert interior_pokes == 0, f"SM_NaturalPool_01 had {interior_pokes} interior terrain pokes!"
    assert dry_skirts_total > 0 and dry_skirts_tucked == dry_skirts_total, (
        f"SM_NaturalPool_01 dry bank skirts not 100% underground: {dry_skirts_tucked}/{dry_skirts_total}"
    )
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build v0.1.5 full-span ART-002 stream and flared pool FBX meshes.")
    parser.add_argument("--vars", default="ArtSource/Terrain/HomeValley.vars.json")
    parser.add_argument("--h16", default="Staging/Terrain/T_HomeValley_H16.png")
    parser.add_argument("--output-dir", default="Staging/Meshes/Water")
    args = parser.parse_args(parse_script_args())

    vars_path = Path(args.vars)
    vars_cfg = json.loads(vars_path.read_text(encoding="utf-8"))
    terrain_grid = load_h16_meters(Path(args.h16), vars_cfg) if args.h16 else None
    out_dir = Path(args.output_dir)

    pool_cfg = vars_cfg["naturalPoolMeters"]
    trough_cfg = vars_cfg.get("streamTroughMeters", {})
    channel = evaluate_perturbed_channel(
        vars_cfg["streamWaypointsMeters"],
        samples_per_seg=28,
        pool_cfg=pool_cfg,
        seed=int(vars_cfg.get("seed", 20260101)),
        r_ref_m=float(trough_cfg.get("curvatureRefRadiusM", DEFAULT_CURVATURE_REF_RADIUS_M)),
    )
    flared_pool_r, open_throats = compute_flared_pool_profile(channel, pool_cfg)

    build_stream_ribbon(vars_cfg, terrain_grid, out_dir / "SM_StreamRibbon_01.fbx", flared_pool_r=flared_pool_r)
    build_natural_pool(
        vars_cfg,
        terrain_grid,
        out_dir / "SM_NaturalPool_01.fbx",
        channel=channel,
        flared_pool_r=flared_pool_r,
        open_throats=open_throats,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
