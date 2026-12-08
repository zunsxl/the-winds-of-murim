#!/usr/bin/env python3
"""Deterministic Home Valley terrain heightmap & biome weightmask generator.

Generates:
  - Staging/Terrain/T_HomeValley_H16.png (2521x2521, 16-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Meadow.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Bench.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Rock.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Woodland.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Streambed.png (2521x2521, 8-bit grayscale PNG)

Conforms to:
  - Content/Data/ValleyBounds.json (DEC-043: 2521x2521, 100 cm spacing, ZScale=100)
  - ArtSource/Terrain/HomeValley.vars.json & HomeValley.terrain
  - docs/references/v0.1.0/valley-composition-outline-v2.jpg
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise_2d(
    shape: Tuple[int, int],
    grid_cells: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Deterministic smooth 2D value noise in [-1, 1] using bicubic-like smoothing."""
    h, w = shape
    coarse = rng.uniform(-1.0, 1.0, size=(grid_cells + 1, grid_cells + 1)).astype(np.float32)
    ys = np.linspace(0.0, grid_cells, h, dtype=np.float32)
    xs = np.linspace(0.0, grid_cells, w, dtype=np.float32)
    yi = np.clip(np.floor(ys).astype(np.int32), 0, grid_cells - 1)
    xi = np.clip(np.floor(xs).astype(np.int32), 0, grid_cells - 1)
    yf = ys - yi
    xf = xs - xi
    sy = yf * yf * (3.0 - 2.0 * yf)
    sx = xf * xf * (3.0 - 2.0 * xf)

    c00 = coarse[yi[:, None], xi[None, :]]
    c10 = coarse[yi[:, None], xi[None, :] + 1]
    c01 = coarse[yi[:, None] + 1, xi[None, :]]
    c11 = coarse[yi[:, None] + 1, xi[None, :] + 1]

    top = c00 + (c10 - c00) * sx[None, :]
    bot = c01 + (c11 - c01) * sx[None, :]
    return top + (bot - top) * sy[:, None]


def fbm_2d(
    shape: Tuple[int, int],
    octaves: List[Tuple[int, float]],
    rng: np.random.Generator,
) -> np.ndarray:
    acc = np.zeros(shape, dtype=np.float32)
    weight_sum = 0.0
    for cells, amp in octaves:
        acc += amp * value_noise_2d(shape, cells, rng)
        weight_sum += amp
    return acc / max(weight_sum, 1e-6)


def sample_polyline_field(
    world_x: np.ndarray,
    world_y: np.ndarray,
    waypoints: List[List[float]],
    samples_per_seg: int = 12,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute distance to stream centerline, interpolated Z, and local half-width."""
    pts = np.asarray(waypoints, dtype=np.float64)
    # Catmull-Rom-like dense interpolation using simple cubic Hermite along segments
    dense_list = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        t_vals = np.linspace(0.0, 1.0, samples_per_seg, endpoint=(i == n - 2))
        for t in t_vals:
            t2 = t * t
            t3 = t2 * t
            # Catmull-Rom basis
            val = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            dense_list.append(val)
    dense = np.asarray(dense_list, dtype=np.float32)

    # Compute minimum distance to polyline segments in vectorized chunks
    best_dist2 = np.full(world_x.shape, 1e18, dtype=np.float32)
    best_z = np.zeros(world_x.shape, dtype=np.float32)
    best_w = np.full(world_x.shape, 15.0, dtype=np.float32)

    for i in range(len(dense) - 1):
        ax, ay, az, aw = dense[i]
        bx, by, bz, bw = dense[i + 1]
        vx = bx - ax
        vy = by - ay
        seg_len2 = vx * vx + vy * vy + 1e-6
        proj = ((world_x - ax) * vx + (world_y - ay) * vy) / seg_len2
        proj = np.clip(proj, 0.0, 1.0)
        cx = ax + proj * vx
        cy = ay + proj * vy
        dx = world_x - cx
        dy = world_y - cy
        d2 = dx * dx + dy * dy
        mask = d2 < best_dist2
        if np.any(mask):
            best_dist2[mask] = d2[mask]
            best_z[mask] = az + proj[mask] * (bz - az)
            best_w[mask] = aw + proj[mask] * (bw - aw)

    return np.sqrt(best_dist2), best_z, best_w


def apply_thermal_erosion(
    height_m: np.ndarray,
    iterations: int,
    talus_angle_deg: float,
    cell_size_m: float,
) -> np.ndarray:
    """Deterministic talus-angle thermal erosion softening cliffs into sandstone scree."""
    h = height_m.copy()
    talus = math.tan(math.radians(talus_angle_deg)) * cell_size_m
    rate = 0.22
    for _ in range(iterations):
        # 4-neighbor differences
        d_up = np.zeros_like(h)
        d_dn = np.zeros_like(h)
        d_lt = np.zeros_like(h)
        d_rt = np.zeros_like(h)

        d_up[1:, :] = h[1:, :] - h[:-1, :]
        d_dn[:-1, :] = h[:-1, :] - h[1:, :]
        d_lt[:, 1:] = h[:, 1:] - h[:, :-1]
        d_rt[:, :-1] = h[:, :-1] - h[:, 1:]

        f_up = np.maximum(d_up - talus, 0.0)
        f_dn = np.maximum(d_dn - talus, 0.0)
        f_lt = np.maximum(d_lt - talus, 0.0)
        f_rt = np.maximum(d_rt - talus, 0.0)

        outflow = rate * 0.25 * (f_up + f_dn + f_lt + f_rt)
        inflow = np.zeros_like(h)
        inflow[:-1, :] += rate * 0.25 * f_up[1:, :]
        inflow[1:, :] += rate * 0.25 * f_dn[:-1, :]
        inflow[:, :-1] += rate * 0.25 * f_lt[:, 1:]
        inflow[:, 1:] += rate * 0.25 * f_rt[:, :-1]
        h = h - outflow + inflow
    return h


def load_env_local(repo_root: Path) -> Dict[str, str]:
    env_map: Dict[str, str] = {}
    env_file = repo_root / ".env.local"
    if not env_file.is_file():
        return env_map
    for raw_line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env_map[k.strip()] = v.strip().strip('"').strip("'")
    return env_map


def maybe_run_gaea_swarm(
    repo_root: Path,
    terrain_file: Path,
    vars_file: Path,
    output_dir: Path,
    resolution: int,
) -> bool:
    """Optionally invoke Gaea.Swarm.exe if explicitly requested and compatible."""
    env_local = load_env_local(repo_root)
    gaea_bin = os.environ.get("GAEA_SWARM") or env_local.get("GAEA_SWARM", "")
    if not gaea_bin or not Path(gaea_bin).is_file():
        return False

    def _to_win_path(p: Path) -> str:
        if gaea_bin.lower().endswith(".exe") and shutil.which("wslpath"):
            return subprocess.check_output(["wslpath", "-w", str(p)], text=True).strip()
        return str(p)

    cmd = [
        gaea_bin,
        "--Filename",
        _to_win_path(terrain_file),
        "--vars",
        _to_win_path(vars_file),
        "--resolution",
        str(resolution),
        "--output",
        _to_win_path(output_dir),
    ]
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return proc.returncode == 0 and (output_dir / "T_HomeValley_H16.png").is_file()


def generate_home_valley(
    vars_path: Path,
    bounds_path: Path,
    output_dir: Path,
    seed_override: int | None = None,
) -> Dict[str, object]:
    vars_cfg = json.loads(vars_path.read_text(encoding="utf-8"))
    bounds_cfg = json.loads(bounds_path.read_text(encoding="utf-8"))

    res = int(bounds_cfg["landscapeResolution"])
    spacing_m = float(bounds_cfg["vertexSpacingCm"]) / 100.0
    half_extent_m = float(bounds_cfg["landscapeHalfExtentCm"]) / 100.0
    z_scale = float(bounds_cfg["landscapeZScale"])

    assert res == int(vars_cfg["resolution"]), (
        f"Resolution mismatch: ValleyBounds={res} vs HomeValley.vars={vars_cfg['resolution']}"
    )
    assert res == 2521, f"Expected DEC-043 resolution 2521, got {res}"

    seed = int(seed_override if seed_override is not None else vars_cfg["seed"])
    rng = np.random.default_rng(seed)

    # Coordinate grids: X = col (-1260..+1260, +X = North), Y = row (-1260..+1260, +Y = East)
    coords = np.linspace(-half_extent_m, half_extent_m, res, dtype=np.float32)
    world_y, world_x = np.meshgrid(coords, coords, indexing="ij")

    shape = (res, res)

    # Multi-octave deterministic noise fields
    macro_noise = fbm_2d(shape, [(6, 0.55), (14, 0.30), (32, 0.15)], rng)
    ridge_noise = 1.0 - np.abs(fbm_2d(shape, [(8, 0.50), (20, 0.32), (48, 0.18)], rng))
    detail_noise = fbm_2d(shape, [(40, 0.50), (96, 0.32), (200, 0.18)], rng)

    # 1. Outer Mountain Amphitheater Bowl (160-240 m crests beyond playable rim)
    # Softly warped radial distance so ridges feel natural and organic
    warp_x = world_x + 95.0 * macro_noise
    warp_y = world_y + 95.0 * fbm_2d(shape, [(6, 0.6), (16, 0.4)], rng)
    # Slightly elongated along N-S / E-W matching valley-composition-outline-v2.jpg
    r_ellip = np.sqrt((warp_x / 720.0) ** 2 + (warp_y / 730.0) ** 2)

    # Base bowl rises smoothly from 10 m inside playable core to 165-235 m along outer ridges
    rim_factor = smoothstep(0.76, 1.52, r_ellip)
    # Extra dramatic NE escarpment (around NE Slope Spring) and NW/N wall
    ne_escarpment = smoothstep(220.0, 740.0, world_x) * smoothstep(140.0, 680.0, world_y)
    north_wall = smoothstep(520.0, 980.0, world_x)
    # Carve a natural southern outflow gorge around (X < -580, Y ~ +340..+480)
    south_gorge_y = 330.0 + np.clip((-world_x - 600.0) * 0.22, 0.0, 160.0)
    south_gorge = smoothstep(-480.0, -760.0, world_x) * (
        1.0 - smoothstep(70.0, 290.0, np.abs(world_y - south_gorge_y))
    )

    ridge_height = (
        12.0
        + rim_factor * (162.0 + 52.0 * ridge_noise + 22.0 * macro_noise)
        + ne_escarpment * (42.0 + 20.0 * ridge_noise)
        + north_wall * 18.0
    )
    # Open the southern river valley exit so stream descends cleanly to south rim
    ridge_height = ridge_height * (1.0 - 0.88 * south_gorge) + 8.0 * south_gorge

    # 2. Upper Sect Ground — NW Terraced Plateau (45-85 m, two broad stepped benches)
    # Lower bench (52 m): X in [+60, +560], Y in [-620, -40]
    dx_lb = (world_x - 280.0 + 35.0 * macro_noise) / 260.0
    dy_lb = (world_y + 330.0 + 35.0 * macro_noise) / 290.0
    lower_bench_mask = 1.0 - smoothstep(0.68, 1.05, np.sqrt(dx_lb * dx_lb + dy_lb * dy_lb))

    # Upper bench (80 m): nested deeper in NW (X in [+220, +600], Y in [-560, -140])
    dx_ub = (world_x - 405.0 + 28.0 * macro_noise) / 185.0
    dy_ub = (world_y + 345.0 + 28.0 * macro_noise) / 210.0
    upper_bench_mask = 1.0 - smoothstep(0.66, 1.02, np.sqrt(dx_ub * dx_ub + dy_ub * dy_ub))

    # Exclude the NE stream corridor from benches
    lower_bench_target = 51.0 + 3.0 * macro_noise + 1.2 * detail_noise
    upper_bench_target = 79.0 + 3.5 * macro_noise + 1.2 * detail_noise

    height_m = ridge_height.copy()
    height_m = height_m * (1.0 - lower_bench_mask) + lower_bench_target * lower_bench_mask
    height_m = height_m * (1.0 - upper_bench_mask) + upper_bench_target * upper_bench_mask

    # 3. Future Village Clearing (0-15 m, SW/West-Central broad buildable meadow floor)
    dx_vc = (world_x + 250.0 + 30.0 * macro_noise) / 345.0
    dy_vc = (world_y + 245.0 + 30.0 * macro_noise) / 320.0
    village_mask = 1.0 - smoothstep(0.68, 1.06, np.sqrt(dx_vc * dx_vc + dy_vc * dy_vc))
    # Keep village clearing below the NW bench riser
    village_mask *= 1.0 - smoothstep(0.15, 0.65, lower_bench_mask)
    village_target = 9.2 + 2.6 * macro_noise + 0.6 * detail_noise
    height_m = height_m * (1.0 - village_mask) + village_target * village_mask

    # 4. East Poolside Meadow (0-15 m, SE/East flat buildable meadow beside Natural Pool)
    dx_em = (world_x + 265.0 + 25.0 * macro_noise) / 305.0
    dy_em = (world_y - 435.0 + 25.0 * macro_noise) / 215.0
    east_meadow_mask = 1.0 - smoothstep(0.66, 1.04, np.sqrt(dx_em * dx_em + dy_em * dy_em))
    east_meadow_target = 8.4 + 2.4 * macro_noise + 0.55 * detail_noise
    height_m = height_m * (1.0 - east_meadow_mask) + east_meadow_target * east_meadow_mask

    # 5. Subtle mid-valley woodland knoll between stream & East Poolside Meadow (central-east)
    dx_kn = (world_x - 35.0) / 170.0
    dy_kn = (world_y - 290.0) / 160.0
    knoll_mask = 1.0 - smoothstep(0.45, 1.0, np.sqrt(dx_kn * dx_kn + dy_kn * dy_kn))
    height_m += knoll_mask * (18.0 + 6.0 * ridge_noise)

    # 6. Stratified sandstone stepping on steep slopes (Golden Loess & Sandstone look)
    step_size = 9.0
    stratified = height_m + 1.45 * np.sin((height_m / step_size) * 2.0 * math.pi)
    steep_blend = smoothstep(26.0, 125.0, height_m) * (1.0 - lower_bench_mask * 0.85) * (1.0 - upper_bench_mask * 0.9)
    height_m = height_m * (1.0 - 0.55 * steep_blend) + stratified * (0.55 * steep_blend)

    # 7. Carve Winding Mountain Stream & Natural Pool (135 m NE spring -> 4 m pool -> south exit)
    stream_dist, stream_z, stream_half_w = sample_polyline_field(
        world_x, world_y, vars_cfg["streamWaypointsMeters"]
    )

    # Pool basin ellipse
    pool_cfg = vars_cfg["naturalPoolMeters"]
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    prx = float(pool_cfg["radiusX"])
    pry = float(pool_cfg["radiusY"])
    pang = math.radians(float(pool_cfg["rotationDeg"]))
    cp, sp = math.cos(pang), math.sin(pang)
    dxp = world_x - px0
    dyp = world_y - py0
    rxp = dxp * cp - dyp * sp
    ryp = dxp * sp + dyp * cp
    pool_r = np.sqrt((rxp / prx) ** 2 + (ryp / pry) ** 2)
    pool_basin = 1.0 - smoothstep(0.62, 1.28, pool_r)
    pool_bed_z = float(pool_cfg["waterSurfaceZ"]) - float(pool_cfg["bedDepth"]) * (
        1.0 - smoothstep(0.0, 0.95, pool_r)
    )

    # Stream channel carving: smooth valley shoulder (3.2x width) + bed trough (1.0x width)
    shoulder_t = 1.0 - smoothstep(stream_half_w * 0.9, stream_half_w * 3.4, stream_dist)
    bed_t = 1.0 - smoothstep(stream_half_w * 0.35, stream_half_w * 1.15, stream_dist)

    # Lower terrain into the stream shoulder, then carve the riverbed 1.6 m below water surface
    shoulder_target = np.minimum(height_m, stream_z + 5.5)
    height_m = height_m * (1.0 - shoulder_t * 0.82) + shoulder_target * (shoulder_t * 0.82)
    bed_target = stream_z - 1.6
    height_m = height_m * (1.0 - bed_t) + bed_target * bed_t

    # Carve Natural Pool basin cleanly to waterSurfaceZ - bedDepth
    height_m = height_m * (1.0 - pool_basin) + pool_bed_z * pool_basin

    # 8. Fine detail noise & deterministic thermal erosion
    detail_amp = float(vars_cfg["erosion"]["detailNoiseAmplitudeM"])
    flat_protect = np.clip(village_mask + east_meadow_mask + lower_bench_mask + upper_bench_mask + bed_t + pool_basin, 0.0, 1.0)
    height_m += detail_noise * detail_amp * (1.0 - 0.72 * flat_protect)

    height_m = apply_thermal_erosion(
        height_m,
        iterations=int(vars_cfg["erosion"]["thermalIterations"]),
        talus_angle_deg=float(vars_cfg["erosion"]["talusAngleDeg"]),
        cell_size_m=spacing_m,
    )
    height_m = gaussian_filter(height_m, sigma=float(vars_cfg["erosion"]["hydraulicBlurSigma"]))

    # Clamp to physical envelope [-4 m, 240 m]
    height_m = np.clip(height_m, -4.0, 240.0)

    # Convert meters to UE5 16-bit grayscale (ZScale = 100.0 -> 32768 = 0 m, 128 units/m)
    zero_u16 = float(vars_cfg["u16ZeroElevation"])
    units_per_m = float(vars_cfg["u16UnitsPerMeter"])
    assert abs(z_scale - 100.0) < 1e-4, "Expected ZScale=100.0"
    height_u16 = np.clip(np.round(zero_u16 + height_m * units_per_m), 0, 65535).astype(np.uint16)

    # 9. Compute 5 Normalized 8-bit Biome Weightmasks
    gy, gx = np.gradient(height_m, spacing_m)
    slope_deg = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))

    # Streambed: riverbed + natural pool + narrow gravel shoreline
    w_streambed = np.clip(
        np.maximum(
            1.0 - smoothstep(stream_half_w * 0.75, stream_half_w * 1.45, stream_dist),
            1.0 - smoothstep(0.82, 1.18, pool_r),
        ),
        0.0,
        1.0,
    )

    # Rock: steep sandstone slopes (>26 deg), escarpments, and high exposed ridge crags (>155 m)
    w_rock = np.clip(
        np.maximum(
            smoothstep(24.0, 38.0, slope_deg),
            smoothstep(148.0, 195.0, height_m) * (0.55 + 0.45 * ridge_noise),
        ),
        0.0,
        1.0,
    )
    w_rock *= 1.0 - 0.85 * w_streambed

    # Bench: gentle upper terraced sect plateau (40-92 m, slope < 20 deg)
    bench_zone = np.clip(lower_bench_mask + upper_bench_mask, 0.0, 1.0)
    w_bench = (
        bench_zone
        * smoothstep(36.0, 44.0, height_m)
        * (1.0 - smoothstep(86.0, 102.0, height_m))
        * (1.0 - smoothstep(14.0, 24.0, slope_deg))
    )
    w_bench *= (1.0 - w_streambed) * (1.0 - w_rock)

    # Meadow: broad valley floor clearings (0-18 m, slope < 12 deg)
    meadow_zone = np.clip(village_mask + east_meadow_mask, 0.0, 1.0)
    w_meadow = (
        meadow_zone
        * (1.0 - smoothstep(14.5, 22.0, height_m))
        * (1.0 - smoothstep(9.0, 16.0, slope_deg))
    )
    w_meadow *= (1.0 - w_streambed) * (1.0 - w_rock) * (1.0 - w_bench)

    # Woodland: remaining mid-slopes, stream-bank groves, valley borders, and forested flanks
    w_woodland = np.clip(1.0 - (w_streambed + w_rock + w_bench + w_meadow), 0.0, 1.0)

    # Normalize all 5 weights to sum exactly to 1.0 everywhere
    w_stack = np.stack([w_meadow, w_bench, w_rock, w_woodland, w_streambed], axis=0)
    w_sum = np.maximum(np.sum(w_stack, axis=0, keepdims=True), 1e-6)
    w_norm = w_stack / w_sum

    # Quantize to 8-bit uint8 (0..255)
    masks_u8 = np.clip(np.round(w_norm * 255.0), 0, 255).astype(np.uint8)

    output_dir.mkdir(parents=True, exist_ok=True)
    h16_path = output_dir / "T_HomeValley_H16.png"
    Image.frombuffer(
        "I;16",
        (res, res),
        height_u16.astype("<u2").tobytes(),
        "raw",
        "I;16",
        0,
        1,
    ).save(h16_path, format="PNG")

    mask_names = [
        "T_HomeValley_Mask_Meadow.png",
        "T_HomeValley_Mask_Bench.png",
        "T_HomeValley_Mask_Rock.png",
        "T_HomeValley_Mask_Woodland.png",
        "T_HomeValley_Mask_Streambed.png",
    ]
    for idx, fname in enumerate(mask_names):
        Image.fromarray(masks_u8[idx], mode="L").save(output_dir / fname, format="PNG")

    # Gather elevation telemetry for verification
    playable_mask = (np.abs(world_x) <= 700.0) & (np.abs(world_y) <= 700.0)
    stats = {
        "resolution": res,
        "seed": seed,
        "height_min_m": round(float(height_m.min()), 2),
        "height_max_m": round(float(height_m.max()), 2),
        "playable_min_m": round(float(height_m[playable_mask].min()), 2),
        "playable_max_m": round(float(height_m[playable_mask].max()), 2),
        "village_clearing_mean_m": round(float(height_m[village_mask > 0.7].mean()), 2),
        "east_poolside_meadow_mean_m": round(float(height_m[east_meadow_mask > 0.7].mean()), 2),
        "lower_bench_mean_m": round(float(height_m[(lower_bench_mask > 0.7) & (upper_bench_mask < 0.2)].mean()), 2),
        "upper_bench_mean_m": round(float(height_m[upper_bench_mask > 0.7].mean()), 2),
        "mask_coverage_pct": {
            "Meadow": round(float((masks_u8[0] > 127).mean() * 100.0), 2),
            "Bench": round(float((masks_u8[1] > 127).mean() * 100.0), 2),
            "Rock": round(float((masks_u8[2] > 127).mean() * 100.0), 2),
            "Woodland": round(float((masks_u8[3] > 127).mean() * 100.0), 2),
            "Streambed": round(float((masks_u8[4] > 127).mean() * 100.0), 2),
        },
    }
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Home Valley 16-bit heightmap and 5 biome masks.")
    parser.add_argument("--config", default="ArtSource/Terrain/HomeValley.vars.json", help="Terrain vars JSON")
    parser.add_argument("--bounds", default="Content/Data/ValleyBounds.json", help="ValleyBounds JSON")
    parser.add_argument("--terrain", default="ArtSource/Terrain/HomeValley.terrain", help="Gaea 2 terrain template")
    parser.add_argument("--output", default="Staging/Terrain", help="Output staging directory")
    parser.add_argument("--seed", type=int, default=None, help="Optional deterministic seed override")
    parser.add_argument("--use-gaea", action="store_true", help="Attempt Gaea 2 Swarm build first")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    vars_path = Path(args.config) if Path(args.config).is_absolute() else repo_root / args.config
    bounds_path = Path(args.bounds) if Path(args.bounds).is_absolute() else repo_root / args.bounds
    terrain_path = Path(args.terrain) if Path(args.terrain).is_absolute() else repo_root / args.terrain
    output_dir = Path(args.output) if Path(args.output).is_absolute() else repo_root / args.output

    if not vars_path.is_file():
        print(f"ERROR: Missing terrain vars file: {vars_path}", file=sys.stderr)
        return 1
    if not bounds_path.is_file():
        print(f"ERROR: Missing valley bounds file: {bounds_path}", file=sys.stderr)
        return 1

    if args.use_gaea and terrain_path.is_file():
        bounds_cfg = json.loads(bounds_path.read_text(encoding="utf-8"))
        if maybe_run_gaea_swarm(repo_root, terrain_path, vars_path, output_dir, int(bounds_cfg["landscapeResolution"])):
            print("Generated Home Valley terrain via Gaea 2 Swarm.")
            return 0
        print("Gaea 2 Swarm unavailable or template fallback triggered; using deterministic Python generator.")

    stats = generate_home_valley(vars_path, bounds_path, output_dir, seed_override=args.seed)
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
