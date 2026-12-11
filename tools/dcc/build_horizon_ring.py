#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-001 SM_HorizonRidgeRing.fbx & ART-008 SM_RidgeCloudBank_01.fbx (v0.1.4 REM1).

Pass 1 Art & Visual Review Remediation (AR-P0-02 / VR-P0-01):
  - Replaces smooth conical clay ramps behind the river mouth and around the perimeter with
    dramatic, jagged, multi-tier overlapping shan-shui karst & alpine mountain silhouettes
    across all 360 degrees matching locked Option A (ART-001-002-007-017-ABC.jpg):
      * Crisp serrated V-ridge mountain massifs with diagonal descending spur ribs and deep misty
        saddles (ZERO single smooth conical clay ramp behind the NW river mouth!).
      * Three sharply separated, ascending, asymmetric overlapping mountain tiers (near craggy
        foothill ridges, mid jagged karst ranges, far towering misty alpine crests).
      * Crisp faceted crag ridge shading (flat/creased mountain ridges, not smooth clay domes)
        strictly inside <= 48,000 tris, H = 760.0 m, R <= 6000.0 m.
  - Preserves SM_RidgeCloudBank_01.fbx (<= 600 tris, H = 85.0 m, R <= 480.0 m).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import export_ue5_fbx, finalize_render_mesh, parse_script_args, reset_scene_cm

# assemble_home_valley.py places SM_HorizonRidgeRing at Z=-12 m, Yaw=+26 deg, Z_scale=0.80
# around the square 2520 m x 2520 m ALandscape (half-extent 1260 m, perimeter Z <= 240 m).
_RING_WORLD_YAW_RAD = math.radians(26.0)
_LANDSCAPE_HALF_EXTENT_M = 1260.0
# NW stream gorge exit sits at (-1260 m, +470 m) -> world azimuth 159.5 deg -> local theta 133.5 deg (2.330 rad)
_GORGE_LOCAL_THETA_RAD = math.atan2(470.0, -1260.0) - _RING_WORLD_YAW_RAD


def _sharp_ridge_wave(theta: float, harmonics: tuple, seed_off: float, power: float = 1.85) -> float:
    """Crisp serrated alpine/karst ridgeline profile in [0, 1] with sharp crest peaks & V-saddles."""
    acc = 0.0
    w_sum = 0.0
    for f, amp, ph in harmonics:
        val = 1.0 - abs(math.sin(theta * f + ph + seed_off))
        acc += amp * (val ** power)
        w_sum += amp
    return acc / max(w_sum, 1e-6)


def _jagged_massif_peaks(theta: float, t_rad: float, tier_center: float, peaks: tuple) -> float:
    """Place asymmetric serrated shan-shui mountain ranges with diagonal spur ribs & secondary crags.

    Unlike smooth exponential cones, each massif forms a sharp triangular ridge spine with offset
    craggy sub-peaks and diagonal buttress ribs that twist as they descend down the flanks.
    """
    best = 0.0
    dt = t_rad - tier_center
    for peak_ang, half_w, amp, skew, twist in peaks:
        # Twist ridge spine diagonally across radial depth -> crisp 3D interlocking mountain spurs!
        d_raw = math.atan2(
            math.sin(theta - (peak_ang + twist * dt)),
            math.cos(theta - (peak_ang + twist * dt)),
        )
        w_eff = half_w * (1.0 + skew) if d_raw > 0.0 else half_w * (1.0 - skew)
        u = abs(d_raw) / max(w_eff, 0.035)
        if u < 2.2:
            # Crisp concave-flanked triangular alpine peak (sharp peak crest, deep valley saddle)
            primary = amp * max(0.0, 1.0 - (u ** 0.78) * 0.56) * math.exp(-0.55 * u * u)
            # Craggy asymmetric twin-tooth sub-peak & jagged ridge shoulder
            sgn = 1.0 if skew >= 0.0 else -1.0
            u_sh = abs(d_raw - sgn * half_w * 0.52) / max(half_w * 0.42, 0.025)
            shoulder = amp * 0.72 * max(0.0, 1.0 - (u_sh ** 0.82) * 0.62) * math.exp(-0.65 * u_sh * u_sh)
            u_sp = abs(d_raw + sgn * half_w * 0.64) / max(half_w * 0.34, 0.025)
            counter = amp * 0.54 * max(0.0, 1.0 - (u_sp ** 0.85) * 0.68) * math.exp(-0.70 * u_sp * u_sp)
            # High-frequency crag tooth serration along the massif ridge crest
            tooth = 0.07 * amp * ((1.0 - abs(math.sin(d_raw * 24.0 + peak_ang * 7.0))) ** 2.0) * max(0.0, 1.0 - u * 0.5)
            h = max(primary, shoulder, counter) + tooth
            if h > best:
                best = h
    return best


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def _square_landscape_edge_radius(local_theta: float) -> float:
    """Exact radial distance from origin to the square +-1260 m ALandscape perimeter in ring-local azimuth."""
    world_az = local_theta + _RING_WORLD_YAW_RAD
    denom = max(abs(math.cos(world_az)), abs(math.sin(world_az)), 1e-5)
    return _LANDSCAPE_HALF_EXTENT_M / denom


def _sharp_radial_band(t_rad: float, center: float, half_w: float) -> float:
    """Sharp-crested triangular mountain range cross-section (avoids smooth rounded clay ramps!)."""
    u = abs(t_rad - center) / max(half_w, 1e-4)
    if u >= 1.85:
        return 0.0
    # Crisp V-crested ridge spine with gently concave piedmont apron
    return max(0.0, (1.0 - 0.54 * u)) * math.exp(-0.75 * u * u)


def ridge_elevation(theta: float, t_rad: float, r_m: float, seed: int) -> float:
    """Three-tier jagged overlapping Jiangnan shan-shui karst & alpine skyline (AR-P0-02 / VR-P0-01).

    Matches locked Option A (ART-001-002-007-017-ABC.jpg):
      - Inner organic foothill seam collar buries the +-1260 m ALandscape edge seamlessly with
        interlocking craggy ridge spurs (leaving the NW river gorge open).
      - Tier 1 (r ~ 1950..2950 m): Sharp craggy near-range overlapping V-ridges framing deep passes.
      - Tier 2 (r ~ 3150..4350 m): Offset jagged karst peaks and sharp serrated saddles behind Tier 1.
      - Tier 3 (r ~ 4450..5750 m): Towering multi-tooth misty alpine karst crests spanning 360 deg.
      - Behind the NW river gorge (local theta ~ 2.33 rad), overlapping offset peaks on left/right
        of Tiers 1, 2, and 3 frame a classic multi-plane shan-shui mountain vista (ZERO smooth clay cone!).
    """
    s0 = (seed % 997) * 0.017

    # Diagonal radial karst gully/rib carving across all peak flanks -> eliminates smooth clay ramps!
    flank_ribs = _sharp_ridge_wave(
        theta + 0.16 * math.sin(t_rad * 11.0 + s0),
        ((9, 0.34, 0.3), (17, 0.28, -1.2), (27, 0.22, 1.9), (39, 0.16, -0.7)),
        s0 * 0.8,
        power=1.65,
    )
    crag_micro = _sharp_ridge_wave(
        theta - 0.12 * math.cos(t_rad * 15.0 - s0),
        ((15, 0.42, 0.7), (29, 0.34, -1.5), (43, 0.24, 2.3)),
        s0 * 1.3,
        power=1.90,
    )

    # Angular distance from the NW stream gorge exit (local theta ~ 2.33 rad -> world ~ 159.5 deg)
    d_gorge = math.atan2(math.sin(theta - _GORGE_LOCAL_THETA_RAD), math.cos(theta - _GORGE_LOCAL_THETA_RAD))
    gorge_collar_mask = 1.0 - 0.94 * math.exp(-((d_gorge / 0.18) ** 2))
    # Deep V-saddle in Tier 1 across gorge exit so Tier 2 & Tier 3 jagged peaks tower cleanly through the gap
    gorge_t1_saddle = 1.0 - 0.56 * math.exp(-((d_gorge / 0.22) ** 2))

    # --- INNER FOOTHILL SEAM COLLAR (undulating craggy spurs sealing the square ALandscape rim) ---
    r_edge = _square_landscape_edge_radius(theta)
    r_meander = (
        82.0 * math.sin(theta * 4.0 + 0.8 + s0)
        + 48.0 * math.cos(theta * 7.0 - 1.3)
        + 28.0 * math.sin(theta * 11.0 + 2.1)
    )
    collar_start = max(1045.0, r_edge - 275.0 + r_meander * 0.52)
    collar_crest = max(1185.0, r_edge + 20.0 + r_meander * 0.52)
    collar_ramp_in = _smoothstep(collar_start, collar_crest, r_m)
    collar_fade_out = 1.0 - _smoothstep(r_edge + 220.0, r_edge + 820.0, r_m)

    collar_ridge = _sharp_ridge_wave(
        theta,
        ((6, 0.34, 0.9), (11, 0.30, -1.4), (17, 0.22, 2.2), (25, 0.14, -0.6)),
        s0 * 0.45,
        power=1.65,
    )
    collar_peaks = _jagged_massif_peaks(
        theta,
        t_rad,
        0.10,
        (
            (-1.05, 0.20, 0.13,  0.26,  0.30),
            (-0.48, 0.21, 0.12, -0.24, -0.28),
            ( 0.14, 0.22, 0.11,  0.22,  0.25),
            ( 0.86, 0.21, 0.12, -0.22, -0.30),
            ( 1.66, 0.19, 0.13,  0.26,  0.32),
            (-1.68, 0.21, 0.12,  0.24, -0.26),
            (-2.38, 0.21, 0.11, -0.25,  0.28),
            ( 2.92, 0.20, 0.12,  0.22, -0.24),
        ),
    )
    collar = (
        collar_ramp_in
        * collar_fade_out
        * gorge_collar_mask
        * (0.40 + 0.12 * collar_ridge + collar_peaks + 0.05 * flank_ribs)
    )

    # --- TIER 1: Near Jagged Overlapping Karst Shoulder Ridges (r ~ 2000..2950 m) ---
    t1_center = 0.255 + 0.042 * math.sin(theta * 3.0 + 0.7) + 0.024 * math.cos(theta * 7.0 - 0.9)
    t1_env = _sharp_radial_band(t_rad, t1_center, 0.108)
    t1_serration = _sharp_ridge_wave(
        theta,
        ((5, 0.28, 0.4), (9, 0.26, -1.2), (15, 0.24, 2.1), (23, 0.22, -0.5)),
        s0,
        power=1.95,
    )
    t1_peaks = _jagged_massif_peaks(
        theta,
        t_rad,
        t1_center,
        (
            # Interlocking jagged flanks framing the NW river gorge (2.33 rad) — open valley pass in middle!
            ( 1.96, 0.13, 0.40,  0.28,  0.55),  # Gorge LEFT dramatic jagged Tier 1 buttress
            ( 2.16, 0.09, 0.28, -0.26, -0.45),  # Gorge LEFT inner interlocking spur
            ( 2.52, 0.10, 0.31,  0.26,  0.48),  # Gorge RIGHT inner interlocking spur
            ( 2.74, 0.14, 0.42, -0.28, -0.52),  # Gorge RIGHT dramatic jagged Tier 1 massif
            # Full 360-deg craggy mountain skyline
            ( 1.46, 0.16, 0.36, -0.24,  0.40),
            ( 0.88, 0.16, 0.35,  0.26, -0.42),
            ( 0.26, 0.15, 0.37, -0.22,  0.38),
            (-0.38, 0.16, 0.38,  0.24, -0.44),
            (-0.98, 0.15, 0.41, -0.26,  0.46),  # PT-06 vista Tier 1 craggy range
            (-1.58, 0.16, 0.37,  0.24, -0.40),
            (-2.28, 0.16, 0.38, -0.24,  0.42),
            (-2.92, 0.15, 0.39,  0.25, -0.38),
        ),
    )
    tier1 = t1_env * gorge_t1_saddle * (0.14 + 0.18 * t1_serration + t1_peaks + 0.07 * flank_ribs + 0.03 * crag_micro)

    # --- TIER 2: Mid Layered Jagged Shan-Shui Karst Ranges (r ~ 3200..4300 m) ---
    t2_center = 0.530 + 0.044 * math.cos(theta * 4.0 - 0.5) + 0.025 * math.sin(theta * 6.0 + 1.3)
    t2_env = _sharp_radial_band(t_rad, t2_center, 0.114)
    t2_serration = _sharp_ridge_wave(
        theta,
        ((5, 0.26, -0.8), (8, 0.26, 1.1), (14, 0.25, -2.0), (23, 0.23, 0.7)),
        s0 * 1.6,
        power=2.05,
    )
    t2_peaks = _jagged_massif_peaks(
        theta,
        t_rad,
        t2_center,
        (
            # Multi-tooth jagged Tier 2 peaks staggered behind the river gorge (NEVER one central cone!)
            ( 1.84, 0.13, 0.48, -0.26, -0.48),
            ( 2.09, 0.11, 0.54,  0.30,  0.56),  # Left-of-gorge sharp sawtooth karst peak
            ( 2.31, 0.08, 0.36, -0.28, -0.42),  # Lower serrated saddle spur in gorge gap
            ( 2.49, 0.11, 0.55, -0.28, -0.54),  # Right-of-gorge tall jagged karst massif
            ( 2.82, 0.14, 0.50,  0.24,  0.46),
            # Remaining 360-deg staggered jagged karst peaks
            ( 1.24, 0.15, 0.50,  0.26,  0.44),
            ( 0.58, 0.16, 0.48, -0.24, -0.46),
            (-0.12, 0.15, 0.51, -0.26,  0.42),
            (-0.74, 0.14, 0.54,  0.28, -0.50),  # PT-06 vista Tier 2 jagged peak
            (-1.28, 0.15, 0.52, -0.24,  0.48),  # PT-06 vista Tier 2 companion peak
            (-1.94, 0.16, 0.50,  0.26, -0.44),
            (-2.66, 0.16, 0.51, -0.22,  0.42),
        ),
    )
    tier2 = t2_env * (0.16 + 0.20 * t2_serration + t2_peaks + 0.08 * flank_ribs + 0.04 * crag_micro)

    # --- TIER 3: Far Towering Misty Alpine & Karst Horizon Crests (r ~ 4500..5780 m) ---
    t3_center = 0.805 + 0.038 * math.sin(theta * 5.0 + 1.4) + 0.022 * math.cos(theta * 9.0 - 0.6)
    t3_env = _sharp_radial_band(t_rad, t3_center, 0.120)
    t3_serration = _sharp_ridge_wave(
        theta,
        ((6, 0.26, 1.4), (10, 0.26, -0.6), (16, 0.25, 2.5), (27, 0.23, -1.3)),
        s0 * 2.4,
        power=2.15,
    )
    t3_peaks = _jagged_massif_peaks(
        theta,
        t_rad,
        t3_center,
        (
            # Towering jagged distant alpine/karst twin-crest skyline behind the river gorge!
            ( 1.78, 0.13, 0.62,  0.26,  0.46),
            ( 2.02, 0.11, 0.68, -0.28, -0.52),
            ( 2.24, 0.10, 0.72,  0.30,  0.54),  # Offset center-left towering jagged shan-shui spire
            ( 2.42, 0.09, 0.66, -0.28, -0.48),  # Offset center-right companion alpine peak (crisp V-notch!)
            ( 2.66, 0.12, 0.70,  0.26,  0.50),
            ( 2.94, 0.13, 0.64, -0.24, -0.44),
            # Remaining 360-deg towering alpine horizon crests
            ( 1.42, 0.15, 0.64, -0.24,  0.42),
            ( 0.90, 0.15, 0.66,  0.26, -0.46),
            ( 0.34, 0.15, 0.68, -0.22,  0.44),
            (-0.28, 0.15, 0.66,  0.26, -0.42),
            (-0.88, 0.13, 0.71, -0.28,  0.50),  # PT-06 vista Tier 3 towering massif
            (-1.24, 0.13, 0.68,  0.24, -0.48),  # PT-06 vista Tier 3 twin peak
            (-1.74, 0.15, 0.66, -0.24,  0.44),
            (-2.30, 0.15, 0.67,  0.26, -0.46),
            (-2.86, 0.15, 0.65, -0.24,  0.42),
        ),
    )
    tier3 = t3_env * (0.20 + 0.22 * t3_serration + t3_peaks + 0.09 * flank_ribs + 0.04 * crag_micro)

    # Crisp max-union separates Tier 1 / Tier 2 / Tier 3 into unmistakable misty overlapping mountain ranges!
    raw = max(collar, tier1, tier2, tier3)

    # Pin exact inner skirt edge (r == 1040 m) & outer perimeter (r == 5998 m) to Z = 0.0 m
    inner_pin = _smoothstep(0.0, 0.015, t_rad)
    outer_taper = min(1.0, (1.0 - t_rad) / 0.042) if t_rad > 0.958 else 1.0
    return max(0.0, raw * inner_pin * outer_taper)


def _organic_planar_uv(x: float, y: float, z: float, outer_r: float) -> Tuple[float, float]:
    """Domain-warped world-planar UV0 in [0.01, 0.99] eliminating polar radial grid stretching."""
    nx = x / outer_r
    ny = y / outer_r
    nz = z / 760.0
    wx = nx + 0.045 * math.sin(ny * 7.3 + nz * 4.1) + 0.022 * math.cos(nx * 11.7 - ny * 6.3)
    wy = ny + 0.045 * math.cos(nx * 6.9 - nz * 3.7) + 0.022 * math.sin(ny * 10.9 + nx * 5.9)
    u = 0.5 + 0.46 * max(-1.0, min(1.0, wx))
    v = 0.5 + 0.46 * max(-1.0, min(1.0, wy))
    return (max(0.01, min(0.99, u)), max(0.01, min(0.99, v)))


def build_horizon_ring(output_path: Path, seed: int = 20260101) -> None:
    reset_scene_cm()

    inner_r = 1040.0
    outer_r = 5998.0
    target_height = 760.0  # Contracted 760.0 m (+/-10%), single 3-tier karst/alpine ring (v0.1.4)
    n_ang = 360
    n_rad = 66  # 360 * 65 * 2 = 46,800 tris (<= 48,000)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    rad_ts = []
    for ir in range(n_rad):
        u = ir / float(n_rad - 1)
        t_rad = 0.68 * (u ** 1.28) + 0.32 * u
        rad_ts.append(t_rad)

    raw_grid = []
    pos_grid = []
    max_raw = 1e-6
    for ir in range(n_rad):
        t_rad = rad_ts[ir]
        r_base = inner_r + (outer_r - inner_r) * t_rad
        row_h = []
        row_xy = []
        for ia in range(n_ang):
            theta = 2.0 * math.pi * ia / float(n_ang)
            if 0 < ir < n_rad - 1:
                r_jit = (
                    22.0 * math.sin(theta * 19.0 + t_rad * 21.0)
                    + 12.0 * math.cos(theta * 31.0 - t_rad * 15.0)
                ) * math.sin(t_rad * math.pi)
                th_jit = 0.0026 * math.sin(theta * 15.0 - t_rad * 25.0) * math.sin(t_rad * math.pi)
            else:
                r_jit = 0.0
                th_jit = 0.0
            r_eff = max(inner_r, min(outer_r, r_base + r_jit))
            th_eff = theta + th_jit
            h = ridge_elevation(th_eff, t_rad, r_eff, seed)
            max_raw = max(max_raw, h)
            row_h.append(h)
            row_xy.append((r_eff * math.cos(th_eff), r_eff * math.sin(th_eff)))
        raw_grid.append(row_h)
        pos_grid.append(row_xy)

    rings = []
    uv_grid = []
    for ir in range(n_rad):
        ring = []
        uv_row = []
        for ia in range(n_ang):
            x, y = pos_grid[ir][ia]
            z = (raw_grid[ir][ia] / max_raw) * target_height
            ring.append(bm.verts.new(Vector((x, y, z))))
            uv_row.append(_organic_planar_uv(x, y, z, outer_r))
        rings.append(ring)
        uv_grid.append(uv_row)

    for ir in range(n_rad - 1):
        for ia in range(n_ang):
            ia_next = (ia + 1) % n_ang
            va, vb, vc, vd = rings[ir][ia], rings[ir + 1][ia], rings[ir + 1][ia_next], rings[ir][ia_next]
            f = bm.faces.new((va, vb, vc, vd))
            f[tag_layer] = 0
            uvs = [uv_grid[ir][ia], uv_grid[ir + 1][ia], uv_grid[ir + 1][ia_next], uv_grid[ir][ia_next]]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    # Smooth normals across the jagged serrated multi-tier peaks eliminate low-poly flat triangle faceting
    obj = finalize_render_mesh(bm, "SM_HorizonRidgeRing", "M_MurimLandscape", smooth_shading=True)
    tri_count = len(obj.data.polygons)
    print(f"[ART-001] SM_HorizonRidgeRing: {tri_count} tris (H={target_height}m, R={inner_r}..{outer_r}m)")
    assert tri_count <= 48000, f"SM_HorizonRidgeRing exceeded 48,000 tris: {tri_count}"
    export_ue5_fbx(output_path)


def build_ridge_cloud_bank(output_path: Path, seed: int = 20260108) -> None:
    """Build ART-008 SM_RidgeCloudBank_01.fbx: curved drifting mountain-saddle cloud ribbon (<=600 tris, H=85m, R<=480m)."""
    _ = seed
    reset_scene_cm()

    target_height = 85.0
    max_radius = 472.0  # Strictly <= 480.0 m

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    layers = [
        (24, 4, 34.0, 445.0, 0.0, 85.0, 44.0, 0.0, 0.0),
        (20, 3, 29.0, 385.0, 12.0, 62.0, 38.0, -34.0, 1.35),
    ]

    for n_seg, n_v, arc_half_deg, arc_r, z0, zh, tilt_out, y_off, phase in layers:
        grid = []
        arc_half = math.radians(arc_half_deg)
        chord_half_r = min(max_radius * 0.96, arc_r)
        r_curv = 1180.0
        for iv in range(n_v + 1):
            tv = iv / float(n_v)
            row = []
            for iu in range(n_seg + 1):
                tu = iu / float(n_seg)
                s = tu * 2.0 - 1.0
                ang = s * arc_half
                x_local = math.sin(ang) * (chord_half_r / max(math.sin(arc_half), 1e-4))
                bow_y = (1.0 - math.cos(ang)) * r_curv * 0.38
                end_taper = math.sin(tu * math.pi) ** 0.55
                billow = (
                    0.55 * math.sin(tu * math.pi * 3.0 + phase)
                    + 0.30 * math.cos(tu * math.pi * 5.0 - phase * 0.7)
                    + 0.15 * math.sin(tu * math.pi * 7.0 + 0.4)
                )
                y_local = y_off + bow_y + tv * tilt_out + math.sin(tv * math.pi) * 18.0 + billow * 12.0 * end_taper
                z_local = z0 + tv * zh * (0.72 + 0.28 * end_taper) + math.sin(tv * math.pi) * 6.5 * billow
                z_local = max(0.0, z_local)

                r_xy = math.hypot(x_local, y_local)
                if r_xy > max_radius * 0.97:
                    sc = (max_radius * 0.97) / r_xy
                    x_local *= sc
                    y_local *= sc
                row.append(bm.verts.new(Vector((x_local, y_local, z_local))))
            grid.append(row)

        for iv in range(n_v):
            v0 = 0.01 + 0.98 * (iv / float(n_v))
            v1 = 0.01 + 0.98 * ((iv + 1) / float(n_v))
            for iu in range(n_seg):
                u0 = 0.01 + 0.98 * (iu / float(n_seg))
                u1 = 0.01 + 0.98 * ((iu + 1) / float(n_seg))
                va, vb, vc, vd = grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]
                f = bm.faces.new((va, vb, vc, vd))
                f[tag_layer] = 0
                for loop, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    loop[uv_layer].uv = uv

    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_sc = target_height / max(z_hi - z_lo, 1e-4)
    for v in bm.verts:
        v.co.z = (v.co.z - z_lo) * z_sc

    def cloud_mask_fn(co_m: Vector, uv: tuple[float, float], _tag: int):
        u_fade = math.sin(max(0.0, min(1.0, (uv[0] - 0.01) / 0.98)) * math.pi) ** 0.7
        v_fade = math.sin(max(0.0, min(1.0, (uv[1] - 0.01) / 0.98)) * math.pi) ** 0.6
        return (u_fade, v_fade, min(1.0, co_m.z / target_height), u_fade * v_fade)

    obj = finalize_render_mesh(
        bm,
        "SM_RidgeCloudBank_01",
        "M_MurimRidgeCloud",
        color_attr_name="CloudFade",
        color_fn=cloud_mask_fn,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-008] SM_RidgeCloudBank_01: {tri_count} tris (H={target_height}m, maxR={final_r:.1f}m <= 480.0m)")
    assert tri_count <= 600, f"SM_RidgeCloudBank_01 exceeded 600 tris: {tri_count}"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build SM_HorizonRidgeRing.fbx and SM_RidgeCloudBank_01.fbx")
    parser.add_argument("--output", default="Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx")
    parser.add_argument("--cloud-output", default="Staging/Meshes/Terrain/SM_RidgeCloudBank_01.fbx")
    parser.add_argument("--seed", type=int, default=20260101)
    args = parser.parse_args(parse_script_args())
    build_horizon_ring(Path(args.output), seed=args.seed)
    if args.cloud_output:
        build_ridge_cloud_bank(Path(args.cloud_output), seed=args.seed + 7)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
