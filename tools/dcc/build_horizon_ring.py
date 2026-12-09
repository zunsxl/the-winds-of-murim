#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-001 SM_HorizonRidgeRing.fbx (DEC-045 Wave 2A Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md & DEC-043 / VR-P0-03):
  - Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx
  - Triangles <= 24,000
  - Height: 670.0 m (dramatic multi-tiered wuxia skyline peaks 450-670 m, strictly inside LINT-ART-06 [420, 680] m!)
  - Radius: Inner = 1240.0 m (overlapping 20 m under +-1260 m Landscape rim), Outer = 6000.0 m
  - Three concentric staggered Chinese shanshui mountain ranges with crisp serrated peaks, deep mountain
    saddles, and angular radial buttress spurs rising majestically above the 220 m valley rim on S/W/N/E!
  - Binary FBX 7.4+, Z-up, X-forward, cm, single mesh, single material, no collision hull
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
        # Sharp ridged triangle wave: peaks at 1.0, crisp V-valleys at 0.0
        val = 1.0 - abs(math.sin(theta * f + ph + seed_off))
        acc += amp * (val ** power)
        w_sum += amp
    return acc / max(w_sum, 1e-6)


def _hero_peak_spires(theta: float, spires: tuple) -> float:
    """Place dramatic distinct Chinese shanshui peak massifs around all four compass vistas."""
    best = 0.0
    for peak_ang, width_rad, amp, lean in spires:
        # Shortest angular distance wrapped to [-pi, pi]
        d = math.atan2(math.sin(theta - peak_ang), math.cos(theta - peak_ang))
        # Asymmetric peak lean (steep escarpment face on one flank, sweeping spur on the other)
        w_eff = width_rad * (1.0 + lean) if d > 0.0 else width_rad * (1.0 - lean)
        x = abs(d) / max(w_eff, 0.04)
        if x < 2.2:
            # Crisp concave-flank mountain spire (not a round gumdrop!)
            h = amp * math.exp(-(x ** 1.35))
            if h > best:
                best = h
    return best


def ridge_elevation(theta: float, t_rad: float, seed: int) -> float:
    """Three-tiered dramatic Chinese wuxia mountain skyline in [0, 1].

    Radii (with r = 1240 + 4758 * t_rad**1.12):
      - Tier 1 (inner foothills & bold rim crags, t_rad ~ 0.14..0.34, r ~ 1700..2650 m):
          Peaks 440-530 m (~13-16 deg above valley floor!) with deep saddles (220 m) revealing Tier 2/3.
      - Tier 2 (mid-distance layered mountain peaks, t_rad ~ 0.42..0.68, r ~ 3000..4300 m):
          Towering staggered wuxia peaks 520-625 m catching layered blue-silver atmospheric mist.
      - Tier 3 (far monumental alpine skyline summits, t_rad ~ 0.72..0.94, r ~ 4500..5700 m):
          Majestic distant skyline summits 560-670 m framing South, West, North, and East horizons.
    """
    s0 = (seed % 997) * 0.017

    # Radial spur fluting so mountain slopes show carved rock ribs & gullies descending from peaks
    spur_detail = _sharp_ridge_wave(
        theta + 0.14 * math.sin(t_rad * 7.5 + s0),
        ((13, 0.38, 0.3), (23, 0.32, -1.1), (37, 0.20, 1.8), (53, 0.10, -0.4)),
        s0 * 0.7,
        power=1.45,
    )

    # --- TIER 1: Inner Rim Mountain Range (peaks ~450-525 m, saddles ~210 m) ---
    # Azimuthal warp shifts ridge crest radially so it snakes naturally like a real range
    t1_center = 0.21 + 0.045 * math.sin(theta * 3.0 + 0.6) + 0.025 * math.cos(theta * 7.0 - 0.9)
    t1_env = math.exp(-((t_rad - t1_center) / 0.115) ** 2)
    t1_ridge = _sharp_ridge_wave(
        theta,
        ((4, 0.30, 0.4), (7, 0.28, -1.2), (13, 0.24, 2.1), (21, 0.18, -0.5)),
        s0,
        power=1.75,
    )
    t1_spires = _hero_peak_spires(
        theta,
        (
            # North (+X, 0 deg) & NE/NW heroic framing crags (clearly visible in PT-06 & PT-01)
            (0.18, 0.19, 0.30, 0.22),
            (0.62, 0.21, 0.28, -0.18),
            (-0.48, 0.22, 0.32, 0.20),
            # East (+Y, +pi/2) & West (-Y, -pi/2) flanking peaks
            (1.38, 0.20, 0.29, -0.22),
            (-1.42, 0.22, 0.31, 0.18),
            # South (-X, pi) flanking gorge peaks leaving a scenic central pass framing Tier 2 & Tier 3!
            (2.58, 0.21, 0.33, 0.24),
            (-2.48, 0.20, 0.30, -0.20),
        ),
    )
    tier1 = t1_env * (0.28 + 0.36 * t1_ridge + t1_spires + 0.08 * spur_detail)

    # --- TIER 2: Mid-Distance Layered Shanshui Peaks (peaks ~530-625 m) ---
    t2_center = 0.51 + 0.055 * math.cos(theta * 4.0 - 0.4) + 0.030 * math.sin(theta * 6.0 + 1.3)
    t2_env = math.exp(-((t_rad - t2_center) / 0.135) ** 2)
    t2_ridge = _sharp_ridge_wave(
        theta,
        ((3, 0.30, -0.8), (6, 0.28, 1.1), (11, 0.25, -2.0), (19, 0.17, 0.7)),
        s0 * 1.6,
        power=1.80,
    )
    t2_spires = _hero_peak_spires(
        theta,
        (
            # Phase-staggered into Tier 1's mountain saddles for majestic layered silhouette depth!
            (-0.14, 0.20, 0.34, -0.20),
            (0.95, 0.22, 0.32, 0.22),
            (-0.92, 0.21, 0.35, -0.18),
            (1.98, 0.20, 0.33, 0.20),
            (-1.95, 0.21, 0.34, -0.22),
            (3.04, 0.22, 0.36, 0.16),  # Towering misty mountain massif seen straight down South outflow gorge!
        ),
    )
    tier2 = t2_env * (0.34 + 0.40 * t2_ridge + t2_spires + 0.09 * spur_detail)

    # --- TIER 3: Far Towering Wuxia Skyline Summits (peaks ~580-670 m) ---
    t3_center = 0.80 + 0.045 * math.sin(theta * 5.0 + 1.5)
    t3_env = math.exp(-((t_rad - t3_center) / 0.13) ** 2)
    t3_ridge = _sharp_ridge_wave(
        theta,
        ((4, 0.32, 1.4), (7, 0.28, -0.6), (12, 0.24, 2.5), (21, 0.16, -1.3)),
        s0 * 2.4,
        power=1.85,
    )
    t3_spires = _hero_peak_spires(
        theta,
        (
            (0.36, 0.22, 0.38, 0.18),
            (-0.66, 0.20, 0.37, -0.22),
            (1.62, 0.21, 0.36, 0.20),
            (-1.68, 0.22, 0.38, -0.18),
            (2.82, 0.23, 0.40, -0.20),
            (-2.85, 0.21, 0.38, 0.22),
        ),
    )
    tier3 = t3_env * (0.40 + 0.42 * t3_ridge + t3_spires + 0.10 * spur_detail)

    # Smooth max preserves crisp deep atmospheric valleys separating the 3 concentric ranges
    raw = max(tier1, tier2, tier3) + 0.10 * (tier1 + tier2)

    # Pin inner seam cleanly at 0 m (t_rad == 0) so it tucks seamlessly beneath the +-1260 m Landscape rim
    inner_skirt = min(1.0, (t_rad / 0.07) ** 1.35)
    outer_taper = min(1.0, (1.0 - t_rad) / 0.05) if t_rad > 0.95 else 1.0
    return max(0.0, raw * inner_skirt * outer_taper)


def build_horizon_ring(output_path: Path, seed: int = 20260101) -> None:
    reset_scene_cm()
    random.seed(seed)

    inner_r = 1240.0
    outer_r = 5998.0
    target_height = 670.0  # Dramatic peaks up to 670 m (strictly inside LINT-ART-06 [420, 680] m!)
    n_ang = 240
    n_rad = 48  # 240 * 47 * 2 = 22,560 tris (<= 24,000, razor-crisp multi-tiered mountain silhouettes!)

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
            # Counter-clockwise viewed from +Z so face normals point UPWARD (+Z)
            va, vb, vc, vd = rings[ir][ia], rings[ir + 1][ia], rings[ir + 1][ia_next], rings[ir][ia_next]
            f = bm.faces.new((va, vb, vc, vd))
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                loop[uv_layer].uv = uv

    obj = finalize_render_mesh(bm, "SM_HorizonRidgeRing", "M_MurimLandscape")
    tri_count = len(obj.data.polygons)
    print(f"[ART-001] SM_HorizonRidgeRing: {tri_count} tris (H={target_height}m, R={inner_r}..{outer_r}m)")
    assert tri_count <= 24000, f"SM_HorizonRidgeRing exceeded 24,000 tris: {tri_count}"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build SM_HorizonRidgeRing.fbx")
    parser.add_argument("--output", default="Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx")
    parser.add_argument("--seed", type=int, default=20260101)
    args = parser.parse_args(parse_script_args())
    build_horizon_ring(Path(args.output), seed=args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
