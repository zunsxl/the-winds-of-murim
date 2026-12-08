#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-001 SM_HorizonRidgeRing.fbx.

Contract (v0.1.0-technical-spec.md, DEC-043):
  - Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx
  - Triangles <= 24,000
  - Height: 420.0 m (z in [0, 420.0 m])
  - Radius: 6000.0 m (Inner = 1240.0 m overlapping 20 m under +-1260 m landscape rim, Outer = 6000.0 m)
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


def ridge_elevation(theta: float, t_rad: float, seed: int) -> float:
    """Multi-harmonic Chinese mountain horizon ridgeline profile in [0, 1]."""
    # Concentric ridge bands (inner foothills -> mid jagged peaks -> distant lofty range)
    band1 = max(0.0, math.sin(t_rad * math.pi)) ** 0.75
    band2 = max(0.0, math.sin(max(0.0, (t_rad - 0.18) / 0.82) * math.pi)) ** 1.15
    # Deterministic harmonic peaks around the 360-degree horizon
    p1 = 0.5 + 0.5 * math.sin(theta * 3.0 + 0.4)
    p2 = 0.5 + 0.5 * math.cos(theta * 7.0 - 1.1)
    p3 = 1.0 - abs(math.sin(theta * 11.0 + 2.3 + seed * 0.001))
    p4 = 1.0 - abs(math.cos(theta * 19.0 - 0.7))
    peaks = 0.34 * p1 + 0.26 * p2 + 0.25 * p3 + 0.15 * p4
    # Layered ridge waves along radius
    ridge_wave = 0.65 + 0.35 * math.sin(t_rad * math.pi * 3.5 + theta * 2.0)
    raw = (0.45 * band1 + 0.55 * band2) * peaks * ridge_wave
    # Pin inner skirt (t_rad == 0) cleanly at 0 m and outer rim gentle drop
    skirt = min(1.0, t_rad / 0.12)
    outer_taper = min(1.0, (1.0 - t_rad) / 0.08) if t_rad > 0.92 else 1.0
    return max(0.0, raw * skirt * outer_taper)


def build_horizon_ring(output_path: Path, seed: int = 20260101) -> None:
    reset_scene_cm()
    random.seed(seed)

    inner_r = 1240.0
    outer_r = 5998.0
    target_height = 420.0
    n_ang = 144
    n_rad = 32  # 144 * 31 * 2 = 8,928 tris (well under 24,000)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Precompute raw heights to normalize exact peak to 420.0 m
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
        # Non-linear radial distribution: denser near inner seam for crisp silhouette
        r = inner_r + (outer_r - inner_r) * (t_rad ** 1.25)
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
            f = bm.faces.new((rings[ir][ia], rings[ir + 1][ia], rings[ir + 1][ia_next], rings[ir][ia_next]))
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                loop[uv_layer].uv = uv

    finalize_render_mesh(bm, "SM_HorizonRidgeRing", "M_MurimLandscape")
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
