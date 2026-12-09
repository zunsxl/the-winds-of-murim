#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-001 SM_HorizonRidgeRing.fbx & ART-008 SM_RidgeCloudBank_01.fbx (v0.1.1).

Contracts (docs/specs/v0.1.1-technical-spec.md, DEC-055, DEC-056):
  - Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx:
      <= 32,000 tris, Height 720.0 m (+/-10%), Radius Inner = 1240.0 m (20 m overlap under +-1260 m Landscape),
      Outer = 6000.0 m, single 3-tier overlapping distant mountain peak ring (no duplicate Far ring):
        * Tier 1 (near shoulder peaks):   260-420 m
        * Tier 2 (mid layered ridges):    420-600 m
        * Tier 3 (far alpine crests):     580-720 m
      Binary FBX 7.4+, Z-up, X-forward, cm, single mesh, single material, no collision hull.
  - Staging/Meshes/Terrain/SM_RidgeCloudBank_01.fbx:
      <= 600 tris, Height 85.0 m (+/-10%), Radius <= 480.0 m, no collision hull;
      curved soft drifting mountain-saddle cloud ribbon for perimeter ridges (1100-2800 m).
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


def ridge_elevation(theta: float, t_rad: float, seed: int) -> float:
    """Three-band overlapping shanshui mountain skyline in [0, 1] scaled to 720 m peak crest.

    Radii (with r = 1240 + 4758 * t_rad**1.12):
      - Tier 1 (near shoulder peaks, t_rad ~ 0.14..0.32, r ~ 1700..2560 m):
          260-420 m (norm ~ 0.36..0.58) with deep mountain saddles revealing Tier 2 & 3 parallax.
      - Tier 2 (mid layered ridges, t_rad ~ 0.42..0.66, r ~ 3000..4200 m):
          420-600 m (norm ~ 0.58..0.83) staggered cleanly into Tier 1 saddles.
      - Tier 3 (distant hazy alpine crests, t_rad ~ 0.72..0.94, r ~ 4500..5700 m):
          580-720 m (norm ~ 0.80..1.00) enclosing every horizon vista with crisp misty peaks.
    """
    s0 = (seed % 997) * 0.017

    # Carved radial buttress ribs & erosion gullies descending peak flanks
    spur_detail = _sharp_ridge_wave(
        theta + 0.14 * math.sin(t_rad * 8.0 + s0),
        ((13, 0.36, 0.3), (23, 0.30, -1.1), (37, 0.22, 1.8), (59, 0.12, -0.4)),
        s0 * 0.7,
        power=1.42,
    )

    # --- TIER 1: Near Shoulder Peaks (260-420 m) ---
    t1_center = 0.20 + 0.045 * math.sin(theta * 3.0 + 0.6) + 0.025 * math.cos(theta * 7.0 - 0.9)
    t1_env = math.exp(-((t_rad - t1_center) / 0.110) ** 2)
    t1_ridge = _sharp_ridge_wave(
        theta,
        ((4, 0.30, 0.4), (7, 0.28, -1.2), (13, 0.24, 2.1), (21, 0.18, -0.5)),
        s0,
        power=1.75,
    )
    t1_spires = _hero_peak_spires(
        theta,
        (
            (0.18, 0.19, 0.20, 0.22),
            (0.62, 0.21, 0.19, -0.18),
            (-0.48, 0.22, 0.22, 0.20),
            (1.38, 0.20, 0.19, -0.22),
            (-1.42, 0.22, 0.21, 0.18),
            (2.58, 0.21, 0.22, 0.24),
            (-2.48, 0.20, 0.20, -0.20),
        ),
    )
    tier1 = t1_env * (0.20 + 0.24 * t1_ridge + t1_spires + 0.06 * spur_detail)

    # --- TIER 2: Mid Layered Shanshui Ridges (420-600 m) ---
    t2_center = 0.50 + 0.055 * math.cos(theta * 4.0 - 0.4) + 0.030 * math.sin(theta * 6.0 + 1.3)
    t2_env = math.exp(-((t_rad - t2_center) / 0.130) ** 2)
    t2_ridge = _sharp_ridge_wave(
        theta,
        ((3, 0.30, -0.8), (6, 0.28, 1.1), (11, 0.25, -2.0), (19, 0.17, 0.7)),
        s0 * 1.6,
        power=1.80,
    )
    t2_spires = _hero_peak_spires(
        theta,
        (
            (-0.14, 0.20, 0.29, -0.20),
            (0.95, 0.22, 0.27, 0.22),
            (-0.92, 0.21, 0.30, -0.18),
            (1.98, 0.20, 0.28, 0.20),
            (-1.95, 0.21, 0.29, -0.22),
            (3.04, 0.22, 0.31, 0.16),
        ),
    )
    tier2 = t2_env * (0.31 + 0.34 * t2_ridge + t2_spires + 0.08 * spur_detail)

    # --- TIER 3: Far Towering Alpine Crests (580-720 m) ---
    t3_center = 0.80 + 0.045 * math.sin(theta * 5.0 + 1.5)
    t3_env = math.exp(-((t_rad - t3_center) / 0.125) ** 2)
    t3_ridge = _sharp_ridge_wave(
        theta,
        ((4, 0.32, 1.4), (7, 0.28, -0.6), (12, 0.24, 2.5), (21, 0.16, -1.3)),
        s0 * 2.4,
        power=1.85,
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

    raw = max(tier1, tier2, tier3) + 0.08 * (tier1 + tier2)

    # Pin inner seam cleanly at 0 m (t_rad == 0) so it tucks seamlessly beneath +-1260 m Landscape rim
    inner_skirt = min(1.0, (t_rad / 0.07) ** 1.35)
    outer_taper = min(1.0, (1.0 - t_rad) / 0.05) if t_rad > 0.95 else 1.0
    return max(0.0, raw * inner_skirt * outer_taper)


def build_horizon_ring(output_path: Path, seed: int = 20260101) -> None:
    reset_scene_cm()
    random.seed(seed)

    inner_r = 1240.0
    outer_r = 5998.0
    target_height = 720.0  # Contracted 720.0 m (+/-10%), single 3-tier ring (DEC-056)
    n_ang = 264
    n_rad = 58  # 264 * 57 * 2 = 30,096 tris (<= 32,000, crisp 3-band shanshui parallax!)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    raw_grid = []
    max_raw = 1e-6
    for ir in range(n_rad):
        t_rad = ir / float(n_rad - 1)
        row_h = []
        for ia in range(n_ang):
            theta = 2.0 * math.pi * ia / float(n_ang)
            h = ridge_elevation(theta, t_rad, seed)
            max_raw = max(max_raw, h)
            row_h.append(h)
        raw_grid.append(row_h)

    rings = []
    for ir in range(n_rad):
        t_rad = ir / float(n_rad - 1)
        r = inner_r + (outer_r - inner_r) * (t_rad ** 1.12)
        ring = []
        for ia in range(n_ang):
            theta = 2.0 * math.pi * ia / float(n_ang)
            z = (raw_grid[ir][ia] / max_raw) * target_height
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            ring.append(bm.verts.new(Vector((x, y, z))))
        rings.append(ring)

    for ir in range(n_rad - 1):
        v0 = 0.01 + 0.98 * (ir / float(n_rad - 1))
        v1 = 0.01 + 0.98 * ((ir + 1) / float(n_rad - 1))
        for ia in range(n_ang):
            ia_next = (ia + 1) % n_ang
            u0 = 0.01 + 0.98 * (ia / float(n_ang))
            u1 = 0.01 + 0.98 * ((ia + 1) / float(n_ang))
            va, vb, vc, vd = rings[ir][ia], rings[ir + 1][ia], rings[ir + 1][ia_next], rings[ir][ia_next]
            f = bm.faces.new((va, vb, vc, vd))
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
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

    # Two softly nested curved shanshui cloud veils (front billowing ribbon + rear drifting wisp veil)
    # Curved gently around mountain saddles so they read organically from both angled top-down and horizon vistas!
    layers = [
        # (n_seg, n_v, arc_half_deg, base_radius_m, z_base_m, z_height_m, tilt_out_m, depth_off_m, phase)
        (24, 4, 34.0, 445.0, 0.0, 85.0, 44.0, 0.0, 0.0),
        (20, 3, 29.0, 385.0, 12.0, 62.0, 38.0, -34.0, 1.35),
    ]

    for n_seg, n_v, arc_half_deg, arc_r, z0, zh, tilt_out, y_off, phase in layers:
        grid = []
        # Center the arc around origin (x along length, y curved gently so max radius <= 472 m)
        arc_half = math.radians(arc_half_deg)
        chord_half_r = min(max_radius * 0.96, arc_r)
        # Radius of curvature R_curv gives gentle bow (~68 m sagitta across ~840 m span)
        r_curv = 1180.0
        for iv in range(n_v + 1):
            tv = iv / float(n_v)
            row = []
            for iu in range(n_seg + 1):
                tu = iu / float(n_seg)
                s = tu * 2.0 - 1.0  # -1..+1 along ribbon length
                ang = s * arc_half
                # Center arc cleanly around origin
                x_local = math.sin(ang) * (chord_half_r / max(math.sin(arc_half), 1e-4))
                bow_y = (1.0 - math.cos(ang)) * r_curv * 0.38
                # Soft cloud billowing along both length and height
                end_taper = math.sin(tu * math.pi) ** 0.55
                billow = (
                    0.55 * math.sin(tu * math.pi * 3.0 + phase)
                    + 0.30 * math.cos(tu * math.pi * 5.0 - phase * 0.7)
                    + 0.15 * math.sin(tu * math.pi * 7.0 + 0.4)
                )
                # Gentle backward/upward canopy lean so angled top-down camera sees soft cloud volume (not a knife edge!)
                y_local = y_off + bow_y + tv * tilt_out + math.sin(tv * math.pi) * 18.0 + billow * 12.0 * end_taper
                z_local = z0 + tv * zh * (0.72 + 0.28 * end_taper) + math.sin(tv * math.pi) * 6.5 * billow
                z_local = max(0.0, z_local)

                # Keep strictly inside max_radius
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

    # Normalize exact vertical span [0.0, 85.0 m]
    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_sc = target_height / max(z_hi - z_lo, 1e-4)
    for v in bm.verts:
        v.co.z = (v.co.z - z_lo) * z_sc

    # Soft upward/outward normals & edge-fade vertex colors (R=edge fade, G=height fade, B=layer)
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
