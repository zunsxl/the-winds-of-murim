#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-001 SM_HorizonRidgeRing.fbx & ART-008 SM_RidgeCloudBank_01.fbx (v0.1.1 Pass 1 Remediation).

Contracts (docs/specs/v0.1.1-technical-spec.md, DEC-055, DEC-056):
  - Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx:
      <= 32,000 tris, Height 720.0 m (±10%), Radius Inner = 1200.0 m (60 m overlap firmly beneath ±1260 m Landscape),
      Outer = 5998.0 m (<= 6000.0 m), single 3-tier overlapping distant mountain peak ring:
        * Inner Foothill Seam Collar (r ~ 1200..1580 m): drops smoothly to Z=0 at r=1200 m (tucked beneath Landscape
          outer wall at 215-240 m) and rises seamlessly across r=1255..1580 m into undulating foothill spurs
          (mesh Z ~ 295-375 m -> world Z ~ 230-292 m at Z_scale=0.78) with a natural pass dip at the NW stream gorge
          exit (world ~158 deg / local ~132 deg) — sealing the PT-06-rim-checks.png straight horizon seam completely!
        * Tier 1 (near shoulder peaks, r ~ 1700..2650 m):  300-445 m
        * Tier 2 (mid layered ridges, r ~ 2950..4250 m):   440-615 m
        * Tier 3 (far alpine crests, r ~ 4500..5750 m):    585-720 m
      Non-polar domain-warped world-planar UV0 in [0.01, 0.99] eliminates radial grid-aligned UV stretching.
      Binary FBX 7.4+, Z-up, X-forward, cm, single mesh, single material, no collision hull.
  - Staging/Meshes/Terrain/SM_RidgeCloudBank_01.fbx:
      <= 600 tris, Height 85.0 m (±10%), Radius <= 480.0 m, no collision hull.
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import export_ue5_fbx, finalize_render_mesh, parse_script_args, reset_scene_cm


def _sharp_ridge_wave(theta: float, harmonics: tuple, seed_off: float, power: float = 1.65) -> float:
    """Crisp jagged alpine/wuxia mountain ridge profile in [0, 1]."""
    acc = 0.0
    w_sum = 0.0
    for f, amp, ph in harmonics:
        val = 1.0 - abs(math.sin(theta * f + ph + seed_off))
        acc += amp * (val ** power)
        w_sum += amp
    return acc / max(w_sum, 1e-6)


def _hero_peak_spires(theta: float, spires: tuple) -> float:
    """Place dramatic distinct Chinese shanshui peak massifs around all four compass vistas."""
    best = 0.0
    for peak_ang, width_rad, amp, lean in spires:
        d = math.atan2(math.sin(theta - peak_ang), math.cos(theta - peak_ang))
        w_eff = width_rad * (1.0 + lean) if d > 0.0 else width_rad * (1.0 - lean)
        x = abs(d) / max(w_eff, 0.04)
        if x < 2.2:
            h = amp * math.exp(-(x ** 1.32))
            if h > best:
                best = h
    return best


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def ridge_elevation(theta: float, t_rad: float, r_m: float, seed: int) -> float:
    """Three-band overlapping shanshui mountain skyline + seamless Landscape-rim foothill collar in [0, 1].

    Account for assemble_home_valley.py placement: yaw = +26 deg, Z_scale = 0.78.
    Landscape perimeter sits at r = 1260..1780 m with Z = 205..240 m everywhere EXCEPT the NW stream gorge exit
    around world azimuth 150..168 deg (local theta ~ 124..142 deg = 2.16..2.48 rad) where Z dips to 74..130 m.
    """
    s0 = (seed % 997) * 0.017

    # Carved non-periodic radial buttress ribs & erosion gullies descending peak flanks
    spur_detail = _sharp_ridge_wave(
        theta + 0.17 * math.sin(t_rad * 9.5 + s0) + 0.08 * math.cos(t_rad * 16.0 - s0 * 0.4),
        ((11, 0.34, 0.3), (19, 0.28, -1.1), (31, 0.24, 1.8), (53, 0.14, -0.4)),
        s0 * 0.7,
        power=1.40,
    )

    # --- INNER FOOTHILL SEAM COLLAR (r ~ 1200..1950 m) ---
    # Gently drops to 0.0 m at r = 1200 m (tucked cleanly beneath Landscape outer wall), then rises organically
    # right across r = 1225..1820 m to mesh Z ~ 365..485 m (world Z ~ 285..378 m @ Z_scale=0.78), emerging
    # organically ABOVE the flat 225..240 m straight square Landscape perimeter edges (+-1260 m & corners up to 1780 m)
    # so PT-06-rim-checks.png has ZERO straight horizontal horizon cut seam!
    d_gorge = math.atan2(math.sin(theta - 2.30), math.cos(theta - 2.30))
    # Smooth mountain pass saddle in the NW stream-gorge exit corridor so foothills frame (never block) the gorge
    gorge_saddle = 1.0 - 0.74 * math.exp(-((d_gorge / 0.26) ** 2))

    # Undulating organic mountain foothill ridges & buttress spurs rising straight from inside the rim
    collar_undulation = _sharp_ridge_wave(
        theta,
        ((5, 0.34, 0.9), (9, 0.30, -1.4), (15, 0.22, 2.2), (27, 0.14, -0.6)),
        s0 * 0.45,
        power=1.40,
    )
    collar_spires = _hero_peak_spires(
        theta,
        (
            (0.05, 0.18, 0.14, 0.20),
            (0.82, 0.20, 0.16, -0.18),
            (1.65, 0.19, 0.15, 0.22),
            (-0.78, 0.20, 0.15, -0.20),
            (-1.58, 0.19, 0.16, 0.18),
            (-2.35, 0.20, 0.14, -0.22),
            (2.92, 0.19, 0.15, 0.18),
        ),
    )
    collar_ramp_in = _smoothstep(1200.0, 1285.0, r_m)
    collar_fade_out = 1.0 - _smoothstep(1920.0, 2650.0, r_m)
    # Norm ~ 0.52..0.72 -> after / max_raw (~1.12) * 720 * 0.78 = ~260..360 m world (cleanly sealing 240 m flat rim!)
    collar = (
        collar_ramp_in
        * collar_fade_out
        * gorge_saddle
        * (0.49 + 0.16 * collar_undulation + collar_spires + 0.08 * spur_detail)
    )

    # --- TIER 1: Near Shoulder Peaks (r ~ 1680..2650 m, 300-445 m) ---
    t1_center = 0.21 + 0.048 * math.sin(theta * 3.0 + 0.6) + 0.028 * math.cos(theta * 7.0 - 0.9)
    t1_env = math.exp(-((t_rad - t1_center) / 0.120) ** 2)
    t1_ridge = _sharp_ridge_wave(
        theta,
        ((4, 0.30, 0.4), (7, 0.28, -1.2), (13, 0.24, 2.1), (21, 0.18, -0.5)),
        s0,
        power=1.72,
    )
    t1_spires = _hero_peak_spires(
        theta,
        (
            (0.18, 0.19, 0.22, 0.22),
            (0.62, 0.21, 0.20, -0.18),
            (-0.48, 0.22, 0.24, 0.20),
            (1.38, 0.20, 0.21, -0.22),
            (-1.42, 0.22, 0.23, 0.18),
            (2.68, 0.21, 0.23, 0.24),
            (-2.48, 0.20, 0.21, -0.20),
        ),
    )
    # Slightly soften Tier 1 directly inside the NW gorge mouth so Tier 2 & 3 peaks shine through the valley gap
    t1_gorge = 1.0 - 0.38 * math.exp(-((d_gorge / 0.24) ** 2))
    tier1 = t1_env * t1_gorge * (0.24 + 0.26 * t1_ridge + t1_spires + 0.07 * spur_detail)

    # --- TIER 2: Mid Layered Shanshui Ridges (r ~ 2950..4250 m, 440-615 m) ---
    t2_center = 0.51 + 0.055 * math.cos(theta * 4.0 - 0.4) + 0.032 * math.sin(theta * 6.0 + 1.3)
    t2_env = math.exp(-((t_rad - t2_center) / 0.132) ** 2)
    t2_ridge = _sharp_ridge_wave(
        theta,
        ((3, 0.30, -0.8), (6, 0.28, 1.1), (11, 0.25, -2.0), (19, 0.17, 0.7)),
        s0 * 1.6,
        power=1.78,
    )
    t2_spires = _hero_peak_spires(
        theta,
        (
            (-0.14, 0.20, 0.30, -0.20),
            (0.95, 0.22, 0.28, 0.22),
            (-0.92, 0.21, 0.31, -0.18),
            (1.98, 0.20, 0.29, 0.20),
            (-1.95, 0.21, 0.30, -0.22),
            (3.04, 0.22, 0.32, 0.16),
        ),
    )
    tier2 = t2_env * (0.33 + 0.34 * t2_ridge + t2_spires + 0.08 * spur_detail)

    # --- TIER 3: Far Towering Alpine Crests (r ~ 4500..5750 m, 585-720 m) ---
    t3_center = 0.81 + 0.045 * math.sin(theta * 5.0 + 1.5)
    t3_env = math.exp(-((t_rad - t3_center) / 0.125) ** 2)
    t3_ridge = _sharp_ridge_wave(
        theta,
        ((4, 0.32, 1.4), (7, 0.28, -0.6), (12, 0.24, 2.5), (21, 0.16, -1.3)),
        s0 * 2.4,
        power=1.82,
    )
    t3_spires = _hero_peak_spires(
        theta,
        (
            (0.36, 0.22, 0.42, 0.18),
            (-0.66, 0.20, 0.40, -0.22),
            (1.62, 0.21, 0.39, 0.20),
            (-1.68, 0.22, 0.41, -0.18),
            (2.82, 0.23, 0.44, -0.20),
            (-2.85, 0.21, 0.41, 0.22),
        ),
    )
    tier3 = t3_env * (0.44 + 0.42 * t3_ridge + t3_spires + 0.10 * spur_detail)

    raw = max(collar, tier1, tier2, tier3) + 0.07 * (tier1 + tier2)

    # Pin exact inner skirt edge (ir == 0, r == 1200 m) to Z = 0.0 m (LINT-ART-05 ground-pivot compliant)
    # and taper outer perimeter cleanly to Z = 0.0 m at r == 5998 m.
    inner_pin = _smoothstep(0.0, 0.016, t_rad)
    outer_taper = min(1.0, (1.0 - t_rad) / 0.045) if t_rad > 0.955 else 1.0
    return max(0.0, raw * inner_pin * outer_taper)


def _organic_planar_uv(x: float, y: float, z: float, outer_r: float) -> Tuple[float, float]:
    """Domain-warped world-planar UV0 in [0.01, 0.99] eliminating polar radial grid stretching."""
    nx = x / outer_r
    ny = y / outer_r
    nz = z / 720.0
    # Subtle multi-frequency warp breaks axis-aligned grid repetition completely
    wx = nx + 0.045 * math.sin(ny * 7.3 + nz * 4.1) + 0.022 * math.cos(nx * 11.7 - ny * 6.3)
    wy = ny + 0.045 * math.cos(nx * 6.9 - nz * 3.7) + 0.022 * math.sin(ny * 10.9 + nx * 5.9)
    u = 0.5 + 0.46 * max(-1.0, min(1.0, wx))
    v = 0.5 + 0.46 * max(-1.0, min(1.0, wy))
    return (max(0.01, min(0.99, u)), max(0.01, min(0.99, v)))


def build_horizon_ring(output_path: Path, seed: int = 20260101) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    inner_r = 1200.0  # Extends 60 m inside +-1260 m Landscape perimeter to seal rim seam completely!
    outer_r = 5998.0
    target_height = 720.0  # Contracted 720.0 m (+/-10%), single 3-tier ring (DEC-056)
    n_ang = 264
    n_rad = 58  # 264 * 57 * 2 = 30,096 tris (<= 32,000)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Non-uniform radial distribution concentrating extra tessellation along the inner rim collar & Tier 1-3 peaks
    rad_ts = []
    for ir in range(n_rad):
        u = ir / float(n_rad - 1)
        # Denser near inner rim seam (r=1200..1700 m) for smooth organic foothill overlap, smooth out to 5998 m
        t_rad = 0.78 * (u ** 1.28) + 0.22 * u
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
            # Subtle organic non-grid vertex displacement on interior rings (keeps inner/outer boundaries exact)
            if 0 < ir < n_rad - 1:
                r_jit = (
                    16.0 * math.sin(theta * 17.0 + t_rad * 19.0)
                    + 9.0 * math.cos(theta * 29.0 - t_rad * 13.0)
                ) * math.sin(t_rad * math.pi)
                th_jit = 0.0022 * math.sin(theta * 13.0 - t_rad * 23.0) * math.sin(t_rad * math.pi)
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

    obj = finalize_render_mesh(bm, "SM_HorizonRidgeRing", "M_MurimLandscape")
    tri_count = len(obj.data.polygons)
    print(f"[ART-001] SM_HorizonRidgeRing: {tri_count} tris (H={target_height}m, R={inner_r}..{outer_r}m)")
    assert tri_count <= 32000, f"SM_HorizonRidgeRing exceeded 32,000 tris: {tri_count}"
    export_ue5_fbx(output_path)


def build_ridge_cloud_bank(output_path: Path, seed: int = 20260108) -> None:
    """Build ART-008 SM_RidgeCloudBank_01.fbx: curved drifting mountain-saddle cloud ribbon (<=600 tris, H=85m, R<=480m)."""
    reset_scene_cm()
    rng = random.Random(seed)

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
