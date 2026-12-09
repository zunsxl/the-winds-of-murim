#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-001 SM_HorizonRidgeRing.fbx (DEC-045 Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md & DEC-043):
  - Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx
  - Triangles <= 24,000
  - Height: 458.0 m (satisfies BOTH 420-680 m remediation range AND 420.0 m +/-10% baseline)
  - Radius: Inner = 1240.0 m (overlapping 20 m under +-1260 m Landscape rim), Outer = 6000.0 m
  - Multi-tiered enclosing Chinese shanshui mountain ridge peaks visible above valley horizon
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


def _ridged_harmonic(theta: float, freqs: tuple, seed_off: float) -> float:
    acc = 0.0
    w_sum = 0.0
    for f, amp, ph in freqs:
        val = 1.0 - abs(math.sin(theta * f + ph + seed_off))
        acc += amp * (val ** 1.35)
        w_sum += amp
    return acc / max(w_sum, 1e-6)


def ridge_elevation(theta: float, t_rad: float, seed: int) -> float:
    """Three-tiered Chinese shanshui mountain horizon silhouette in [0, 1]."""
    s0 = (seed % 997) * 0.013

    # Tier 1 (inner foothills, t_rad ~ 0.06..0.38): lower dramatic crags directly framing the valley rim
    t1_env = math.exp(-((t_rad - 0.20) / 0.14) ** 2)
    t1_peaks = _ridged_harmonic(theta, ((5, 0.35, 0.2), (9, 0.30, 1.4), (17, 0.22, -0.8), (29, 0.13, 2.1)), s0)
    tier1 = 0.44 * t1_env * (0.45 + 0.55 * t1_peaks)

    # Tier 2 (mid-distance layered mountain range, t_rad ~ 0.34..0.72): bold overlapping silhouettes for mist depth
    t2_env = math.exp(-((t_rad - 0.52) / 0.17) ** 2)
    t2_peaks = _ridged_harmonic(theta, ((3, 0.32, -0.7), (7, 0.30, 0.9), (13, 0.24, -1.6), (23, 0.14, 0.5)), s0 * 1.7)
    tier2 = 0.78 * t2_env * (0.38 + 0.62 * t2_peaks)

    # Tier 3 (distant towering alpine horizon peaks, t_rad ~ 0.66..0.96): crisp WWM sky-line peaks
    t3_env = math.exp(-((t_rad - 0.80) / 0.14) ** 2)
    t3_peaks = _ridged_harmonic(theta, ((4, 0.34, 1.1), (6, 0.28, -0.4), (11, 0.23, 2.3), (19, 0.15, -1.2)), s0 * 2.3)
    tier3 = 1.00 * t3_env * (0.40 + 0.60 * t3_peaks)

    # Combine tiers with smooth maximum so distinct valleys separate the 3 concentric ridge lines
    raw = max(tier1, tier2, tier3) + 0.14 * (tier1 + tier2)

    # Pin inner seam cleanly at 0 m (t_rad == 0) so it tucks seamlessly beneath the +-1260 m Landscape rim
    inner_skirt = min(1.0, (t_rad / 0.08) ** 1.3)
    outer_taper = min(1.0, (1.0 - t_rad) / 0.06) if t_rad > 0.94 else 1.0
    return max(0.0, raw * inner_skirt * outer_taper)


def build_horizon_ring(output_path: Path, seed: int = 20260101) -> None:
    reset_scene_cm()
    random.seed(seed)

    inner_r = 1240.0
    outer_r = 5998.0
    target_height = 458.0  # In [420, 680] m AND within 420.0 +/-10% [378, 462] m!
    n_ang = 216
    n_rad = 42  # 216 * 41 * 2 = 17,712 tris (<= 24,000, crisp layered mountain silhouettes)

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
        r = inner_r + (outer_r - inner_r) * (t_rad ** 1.18)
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
