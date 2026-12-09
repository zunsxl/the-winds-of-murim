#!/usr/bin/env python3
"""Deterministic Home Valley terrain heightmap & biome weightmask generator.

Generates (v0.1.1 DEC-056):
  - Staging/Terrain/T_HomeValley_H16.png (2521x2521, 16-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Meadow.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Bench.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Rock.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Woodland.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Streambed.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_ClearingTurf.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Puddle.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Flow.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Cavity.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_HomeValley_Mask_Talus.png (2521x2521, 8-bit grayscale PNG)
  - Staging/Terrain/T_Water_FlowMap.png (1024x1024, 8-bit RGB PNG, spline-baked)

Conforms to:
  - Content/Data/ValleyBounds.json (DEC-043: 2521x2521, 100 cm spacing, ZScale=100)
  - ArtSource/Terrain/HomeValley.vars.json & HomeValley.terrain
  - docs/specs/v0.1.1-technical-spec.md (DEC-055 Family 1 Option A, DEC-056)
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
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates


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


def domain_warped_detail_2d(
    shape: Tuple[int, int],
    rng: np.random.Generator,
) -> np.ndarray:
    """Domain-warped multi-octave fine geological micro-relief (zero regular grid-spacing resonance)."""
    h, w = shape
    warp_x = fbm_2d(shape, [(9, 0.55), (23, 0.30), (51, 0.15)], rng) * 34.0
    warp_y = fbm_2d(shape, [(9, 0.55), (23, 0.30), (51, 0.15)], rng) * 34.0
    yy, xx = np.meshgrid(
        np.arange(h, dtype=np.float32),
        np.arange(w, dtype=np.float32),
        indexing="ij",
    )
    sy = np.clip(yy + warp_y, 0.0, h - 1.0)
    sx = np.clip(xx + warp_x, 0.0, w - 1.0)

    # Balanced octaves spanning ~58m down to ~6.5m so 6-14m band has smooth natural broadband energy
    octaves = [
        (43, 0.34),
        (97, 0.24),
        (193, 0.20),
        (317, 0.22),
    ]
    acc = np.zeros(shape, dtype=np.float32)
    w_sum = 0.0
    for cells, amp in octaves:
        raw = value_noise_2d(shape, cells, rng)
        acc += amp * map_coordinates(raw, [sy, sx], order=1, mode="nearest")
        w_sum += amp
    return acc / max(w_sum, 1e-6)


def domain_warped_ridged_2d(
    shape: Tuple[int, int],
    rng: np.random.Generator,
) -> np.ndarray:
    """Multi-octave domain-warped ridged noise with broadband 1/f geological energy (zero periodic striping)."""
    h, w = shape
    warp_x = fbm_2d(shape, [(6, 0.55), (15, 0.30), (34, 0.15)], rng) * (w * 0.045)
    warp_y = fbm_2d(shape, [(6, 0.55), (15, 0.30), (34, 0.15)], rng) * (h * 0.045)

    # Non-resonant octave cell counts spanning 210 m -> 20 m wavelengths
    base_octaves = [
        (11, 0.44),
        (25, 0.28),
        (53, 0.17),
        (117, 0.11),
    ]
    yy, xx = np.meshgrid(
        np.arange(h, dtype=np.float32),
        np.arange(w, dtype=np.float32),
        indexing="ij",
    )
    sample_y = np.clip(yy + warp_y, 0.0, h - 1.0)
    sample_x = np.clip(xx + warp_x, 0.0, w - 1.0)

    acc = np.zeros(shape, dtype=np.float32)
    w_sum = 0.0
    for cells, amp in base_octaves:
        raw = value_noise_2d(shape, cells, rng)
        warped = map_coordinates(raw, [sample_y, sample_x], order=1, mode="nearest")
        ridged = 1.0 - np.abs(warped)
        # Square ridged signal for sharper natural sandstone gullies & crags without periodicity
        acc += amp * (ridged * ridged)
        w_sum += amp
    return (acc / max(w_sum, 1e-6)) - 0.5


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
) -> Tuple[np.ndarray, np.ndarray]:
    """Deterministic talus-angle thermal erosion softening cliffs into sandstone scree.

    Returns (eroded_height_m, talus_deposit_mask_01).
    """
    h = height_m.copy()
    talus_accum = np.zeros_like(h, dtype=np.float32)
    talus = math.tan(math.radians(talus_angle_deg)) * cell_size_m
    rate = 0.22
    for _ in range(iterations):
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
        talus_accum += np.maximum(inflow - outflow, 0.0)
    talus_norm = np.clip(talus_accum / max(float(np.percentile(talus_accum, 99.0)), 1e-4), 0.0, 1.0)
    return h, talus_norm


def apply_hydraulic_erosion(
    height_m: np.ndarray,
    protect_mask: np.ndarray,
    erosion_cfg: Dict[str, object],
    cell_size_m: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Deterministic multi-pass vectorized stream-power hydraulic erosion & alluvial deposition.

    Carves branching shanshui mountain gullies on unprotected slopes while preserving
    buildable valley clearings, NW sect benches, and waterways. Returns
    (eroded_height_m, flow_mask_01, cavity_mask_01).
    """
    iterations = int(erosion_cfg.get("hydraulicIterations", 14))
    erosion_rate = float(erosion_cfg.get("hydraulicErosionRate", 0.085))
    deposition_rate = float(erosion_cfg.get("hydraulicDepositionRate", 0.055))
    rain_amt = float(erosion_cfg.get("hydraulicRainAmount", 0.015))
    evap = float(erosion_cfg.get("hydraulicEvaporation", 0.32))

    h = height_m.astype(np.float32).copy()
    water = np.zeros_like(h, dtype=np.float32)
    sediment = np.zeros_like(h, dtype=np.float32)
    flow_accum = np.zeros_like(h, dtype=np.float32)
    erode_scale = (1.0 - 0.90 * np.clip(protect_mask, 0.0, 1.0)).astype(np.float32)

    shifts = ((-1, 0), (1, 0), (0, -1), (0, 1))
    for _ in range(iterations):
        water += rain_amt
        diffs = []
        total_pos = np.full_like(h, 1e-6)
        for dy, dx in shifts:
            nb = np.roll(np.roll(h, -dy, axis=0), -dx, axis=1)
            d = np.maximum(h - nb, 0.0)
            diffs.append(d)
            total_pos += d

        slope_local = np.minimum((total_pos - 1e-6) / (4.0 * cell_size_m), 1.5)
        capacity = np.maximum(water * slope_local * 2.4, 0.0)
        delta_s = np.where(
            sediment < capacity,
            erosion_rate * (capacity - sediment) * erode_scale,
            -deposition_rate * (sediment - capacity) * erode_scale,
        )
        delta_s = np.clip(delta_s, -0.45, 0.55)
        h -= delta_s
        sediment = np.maximum(sediment + delta_s, 0.0)

        out_w = water * 0.72
        out_s = sediment * 0.72
        in_w = np.zeros_like(h)
        in_s = np.zeros_like(h)
        for (dy, dx), d in zip(shifts, diffs):
            frac = d / total_pos
            in_w += np.roll(np.roll(out_w * frac, dy, axis=0), dx, axis=1)
            in_s += np.roll(np.roll(out_s * frac, dy, axis=0), dx, axis=1)

        water = np.maximum((water - out_w + in_w) * (1.0 - evap), 0.0)
        sediment = np.maximum(sediment - out_s + in_s, 0.0)
        flow_accum += water

    flow_p98 = max(float(np.percentile(flow_accum, 98.5)), 1e-5)
    flow_norm = np.clip(np.sqrt(flow_accum / flow_p98), 0.0, 1.0)
    h_smooth = gaussian_filter(h, sigma=6.5)
    cavity_raw = np.clip((h_smooth - h) / 4.2, 0.0, 1.0)
    cavity_norm = np.clip(gaussian_filter(cavity_raw, sigma=1.2), 0.0, 1.0)
    return h, flow_norm.astype(np.float32), cavity_norm.astype(np.float32)


def apply_nonperiodic_strata(
    height_m: np.ndarray,
    slope_mask: np.ndarray,
    macro_noise: np.ndarray,
    amplitude_m: float,
) -> np.ndarray:
    """Domain-warped geological sandstone bedding shelves without periodic FFT contour striping."""
    if amplitude_m <= 0.0:
        return height_m
    warped_z = height_m + 22.0 * macro_noise
    shelf_a = np.tanh(np.sin(warped_z * 0.085) * 1.45)
    shelf_b = np.tanh(np.sin(warped_z * 0.041 + 1.3) * 1.35)
    return height_m + (0.60 * shelf_a + 0.40 * shelf_b) * amplitude_m * slope_mask


def generate_stream_flowmap(
    waypoints: List[List[float]],
    pool_cfg: dict,
    half_extent_m: float,
    output_path: Path,
    size: int = 1024,
) -> None:
    """Bake world-aligned 2D FlowMap (R=flowU, G=flowV, B=speed) from Catmull-Rom stream spline."""
    pts = np.asarray(waypoints, dtype=np.float64)
    dense_list = []
    n = len(pts)
    for i in range(n - 1):
        p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(n - 1, i + 2)]
        for t in np.linspace(0.0, 1.0, 16, endpoint=(i == n - 2)):
            t2, t3 = t * t, t * t * t
            val = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            dense_list.append(val)
    dense = np.asarray(dense_list, dtype=np.float32)

    coords = np.linspace(-half_extent_m, half_extent_m, size, dtype=np.float32)
    wy, wx = np.meshgrid(coords, coords, indexing="ij")
    best_d2 = np.full((size, size), 1e18, dtype=np.float32)
    flow_x = np.full((size, size), -0.92, dtype=np.float32)
    flow_y = np.full((size, size), 0.39, dtype=np.float32)
    speed = np.full((size, size), 0.55, dtype=np.float32)

    for i in range(len(dense) - 1):
        ax, ay, az, aw = dense[i]
        bx, by, bz, bw = dense[i + 1]
        vx, vy = bx - ax, by - ay
        seg_len = max(math.hypot(float(vx), float(vy)), 1e-4)
        tx, ty = vx / seg_len, vy / seg_len
        slope_spd = float(np.clip(0.45 + max(0.0, float(az - bz)) / max(seg_len * 0.25, 1.0), 0.35, 1.0))
        proj = np.clip(((wx - ax) * vx + (wy - ay) * vy) / (seg_len * seg_len), 0.0, 1.0)
        d2 = (wx - (ax + proj * vx)) ** 2 + (wy - (ay + proj * vy)) ** 2
        m = d2 < best_d2
        if np.any(m):
            best_d2[m] = d2[m]
            flow_x[m] = tx
            flow_y[m] = ty
            speed[m] = slope_spd

    # Slow & gently swirl current inside Natural Pool basin
    px0, py0 = float(pool_cfg["centerX"]), float(pool_cfg["centerY"])
    prx, pry = max(float(pool_cfg["radiusX"]), 1.0), max(float(pool_cfg["radiusY"]), 1.0)
    pr = np.sqrt(((wx - px0) / prx) ** 2 + ((wy - py0) / pry) ** 2)
    pool_w = 1.0 - smoothstep(0.65, 1.25, pr)
    speed = speed * (1.0 - 0.52 * pool_w)

    flow_x = gaussian_filter(flow_x, sigma=3.0)
    flow_y = gaussian_filter(flow_y, sigma=3.0)
    flen = np.maximum(np.sqrt(flow_x * flow_x + flow_y * flow_y), 1e-4)
    flow_x /= flen
    flow_y /= flen
    speed = np.clip(gaussian_filter(speed, sigma=2.5), 0.15, 1.0)

    rgb = np.stack(
        [
            np.clip(np.rint((flow_x * 0.5 + 0.5) * 255.0), 0, 255),
            np.clip(np.rint((flow_y * 0.5 + 0.5) * 255.0), 0, 255),
            np.clip(np.rint(speed * 255.0), 0, 255),
        ],
        axis=-1,
    ).astype(np.uint8)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb, mode="RGB").save(output_path, format="PNG")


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
    preview_out: Path | None = None,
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
    detail_noise = domain_warped_detail_2d(shape, rng)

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

    # 6. Natural multi-octave domain-warped ridged slope relief (ZERO periodic sine-wave stepping!)
    # Replaces legacy periodic 1.45*sin(2*pi*h/9.0) zebra striping per AR-P0-03 / DEC-045.
    warped_ridged = domain_warped_ridged_2d(shape, rng)
    steep_relief_mask = (
        smoothstep(22.0, 115.0, height_m)
        * (1.0 - lower_bench_mask * 0.88)
        * (1.0 - upper_bench_mask * 0.92)
        * (1.0 - village_mask * 0.95)
        * (1.0 - east_meadow_mask * 0.95)
    )
    height_m = height_m + warped_ridged * (14.5 * steep_relief_mask)

    # 7. Pre-carve stream & pool geometry fields so detail/erosion protect flat zones cleanly
    stream_dist, stream_z, stream_half_w = sample_polyline_field(
        world_x, world_y, vars_cfg["streamWaypointsMeters"]
    )

    # Smoothly raise the broad NE mountain flank beneath the upper descending stream (stream_z > 14 m)
    # so the upper stream flows naturally INSIDE a forested mountain slope instead of creating an
    # extruded 30m aqueduct/embankment wall with 78-deg rocky cliff sides (eliminates upper-stream tan scar, VR-P0-03!).
    upper_flank_need = smoothstep(13.0, 28.0, stream_z)
    # Broad ~260 m-wide natural mountain ridge shoulder supporting the upper stream from NE spring down to valley floor
    broad_flank_w = (1.0 - smoothstep(18.0, 290.0, stream_dist)) * upper_flank_need
    # Gentle natural hillside elevation (>= stream_z + 4.5 m near stream, tapering organically down into valley)
    flank_target = stream_z + 5.5 + 8.0 * macro_noise + 6.0 * ridge_noise
    height_m = np.maximum(height_m, height_m * (1.0 - broad_flank_w) + flank_target * broad_flank_w)
    # Protect flat benches & valley meadows cleanly from the NE slope shoulder
    flat_guard = np.clip(village_mask + east_meadow_mask + lower_bench_mask + upper_bench_mask, 0.0, 1.0)
    height_m = height_m * (1.0 - 0.65 * flat_guard * broad_flank_w) + np.minimum(height_m, flank_target) * (0.65 * flat_guard * broad_flank_w)

    pool_cfg = vars_cfg["naturalPoolMeters"]
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    prx = float(pool_cfg["radiusX"])
    pry = float(pool_cfg["radiusY"])
    pool_water_z = float(pool_cfg["waterSurfaceZ"])
    pool_bed_depth = float(pool_cfg["bedDepth"])
    pang = math.radians(float(pool_cfg["rotationDeg"]))
    cp, sp = math.cos(pang), math.sin(pang)
    dxp = world_x - px0
    dyp = world_y - py0
    rxp = dxp * cp - dyp * sp
    ryp = dxp * sp + dyp * cp
    pool_ang = np.arctan2(ryp / pry, rxp / prx)
    pool_wobble = 1.0 + 0.05 * np.sin(pool_ang * 3.0 + 0.5) + 0.03 * np.cos(pool_ang * 5.0 - 0.8)
    pool_r = np.sqrt((rxp / prx) ** 2 + (ryp / pry) ** 2) / pool_wobble

    # Pre-carve a broad, organic V-shaped mountain ravine around the stream BEFORE thermal/hydraulic erosion
    # so steep upper-slope mountainsides slope gently down to the stream (20-26 deg) instead of leaving a
    # sharp 60-deg straight vertical trench wall / tan scar beside the upper stream (VR-P0-03)!
    d_norm = stream_dist / np.maximum(stream_half_w, 1.0)
    ravine_wobble = 1.0 + 0.14 * macro_noise + 0.06 * detail_noise
    d_ravine = d_norm / np.maximum(ravine_wobble, 0.72)
    corridor_t = 1.0 - smoothstep(1.10, 5.40, d_ravine)
    # Gentle natural ravine floor rising softly outward (~22 deg max side slope) from stream_z + 2.2 m
    ravine_profile = stream_z + 2.2 + np.maximum(d_norm - 1.0, 0.0) * stream_half_w * 0.28
    corridor_target = np.minimum(height_m, ravine_profile)
    height_m = height_m * (1.0 - corridor_t * 0.94) + corridor_target * (corridor_t * 0.94)

    # 8. Fine detail noise, stratified sandstone shelves, hydraulic stream-power erosion & thermal scree
    detail_amp = float(vars_cfg["erosion"]["detailNoiseAmplitudeM"])
    pre_flat_protect = np.clip(
        village_mask
        + east_meadow_mask
        + lower_bench_mask
        + upper_bench_mask
        + (1.0 - smoothstep(0.8, 1.5, d_norm))
        + (1.0 - smoothstep(0.8, 1.35, pool_r)),
        0.0,
        1.0,
    )
    height_m += detail_noise * detail_amp * (1.0 - 0.78 * pre_flat_protect)
    height_m = apply_nonperiodic_strata(
        height_m,
        steep_relief_mask * (1.0 - 0.85 * pre_flat_protect),
        macro_noise,
        float(vars_cfg["erosion"].get("strataAmplitudeM", 3.4)),
    )

    height_m, flow_mask, cavity_mask = apply_hydraulic_erosion(
        height_m,
        pre_flat_protect,
        vars_cfg["erosion"],
        cell_size_m=spacing_m,
    )
    height_m, talus_mask = apply_thermal_erosion(
        height_m,
        iterations=int(vars_cfg["erosion"]["thermalIterations"]),
        talus_angle_deg=float(vars_cfg["erosion"]["talusAngleDeg"]),
        cell_size_m=spacing_m,
    )
    height_m = gaussian_filter(height_m, sigma=float(vars_cfg["erosion"]["hydraulicBlurSigma"]))

    # 9. Deep Smooth Stream Trough (175-210 cm center depth), Shallow Cobble Shelves (0.25-0.85 m along outer
    #    3.5-7.0 m shoreline band), & Natural Pool Basin (240 cm center depth)
    # Carved AFTER global erosion so trough depth, shallow cobble shelves, and smooth bank rise
    # are exact on the 1.0 m Landscape grid with zero terrain triangle poke-through (ART-002, DEC-056).
    trough_cfg = vars_cfg.get("streamTroughMeters", {})
    depth_min_m = float(trough_cfg.get("centerDepthMin", 1.75))
    depth_max_m = float(trough_cfg.get("centerDepthMax", 2.10))
    bank_rise_m = float(trough_cfg.get("bankRiseAboveWater", 1.85))
    shelf_cfg = trough_cfg.get("shallowCobbleShelfMeters", {})
    shelf_band_min_m = float(shelf_cfg.get("bandMinM", 3.5))
    shelf_band_max_m = float(shelf_cfg.get("bandMaxM", 7.0))
    shelf_depth_min_m = float(shelf_cfg.get("depthMinM", 0.25))
    shelf_depth_max_m = float(shelf_cfg.get("depthMaxM", 0.85))

    # Smoothly level stream water elevation to exact Natural Pool surface Z (4.0 m) across the
    # pool entrance/exit confluence so stream trough and pool basin share a single continuous waterline (VR-P0-04).
    pool_level_w = 1.0 - smoothstep(0.95, 1.48, pool_r)
    stream_z_eff = stream_z * (1.0 - pool_level_w) + pool_water_z * pool_level_w
    # Carve bed against min(stream_z, stream_z_eff) so BOTH raw polyline lint & levelled water stay >= 175 cm deep
    stream_z_carve = np.minimum(stream_z, stream_z_eff)

    # Slightly deeper channel in lower wide valley reaches, 1.75-2.10 m across entire length
    lower_reach_t = 1.0 - smoothstep(8.0, 95.0, stream_z_eff)
    stream_center_depth = depth_min_m + (depth_max_m - depth_min_m) * lower_reach_t

    # Organic bank-edge wobble outside the wet channel (prevents ruler-straight upper-stream cut scar!)
    bank_wobble = 1.0 + 0.10 * macro_noise + 0.05 * detail_noise
    d_norm_outer = np.where(d_norm <= 1.0, d_norm, 1.0 + (d_norm - 1.0) / np.maximum(bank_wobble, 0.78))

    # Stream cross-section with explicit shallow-bank cobble shelf (0.25-0.85 m depth along outer 3.5-7.0 m band):
    #   dist_from_shore in [0, shelf_w]: smooth shallow cobble terrace descending from 0.25 m near waterline to ~0.78 m
    #   dist_from_shore > shelf_w: smooth drop from 0.78 m down to stream_center_depth (1.75-2.10 m) at centerline
    shelf_w_stream = np.clip(
        shelf_band_min_m + (shelf_band_max_m - shelf_band_min_m) * lower_reach_t,
        shelf_band_min_m,
        np.minimum(shelf_band_max_m, stream_half_w * 0.42),
    )
    dist_from_shore_s = np.maximum(stream_half_w - stream_dist, 0.0)
    shelf_t_s = np.clip(dist_from_shore_s / np.maximum(shelf_w_stream, 1.0), 0.0, 1.0)
    deep_span_s = np.maximum(stream_half_w - shelf_w_stream, 2.0)
    deep_t_s = np.clip((dist_from_shore_s - shelf_w_stream) / deep_span_s, 0.0, 1.0)
    # Gentle cobble shelf (0.26..0.78 m across outer 3.5-7.0 m band) with subtle natural pebble undulation
    shelf_depth_s = (
        shelf_depth_min_m * smoothstep(0.0, 0.14, shelf_t_s)
        + (shelf_depth_max_m - 0.07 - shelf_depth_min_m) * (smoothstep(0.08, 0.95, shelf_t_s) ** 0.85)
    )
    channel_depth_s = shelf_depth_s + (stream_center_depth - shelf_depth_s) * smoothstep(0.0, 0.82, deep_t_s)
    # Taper right at waterline (d_norm in [0.96, 1.0]) so bank meets water seamlessly with zero saw-tooth step
    waterline_taper_s = 1.0 - smoothstep(0.965, 1.005, d_norm)
    stream_bed_profile = stream_z_carve - channel_depth_s * waterline_taper_s
    # Rise gently (+0.65 m by d_norm=1.18 so +2.0 m skirt tucks safely underground, then smooth +1.85 m by d_norm=1.75)
    stream_bank_min_z = stream_z_eff + bank_rise_m * (smoothstep(1.0, 1.75, d_norm) ** 0.72)
    # On steep upper slopes (height_m > stream_bank_min_z), let the mountainside descend organically
    # from its natural height into the waterline instead of carving a straight embankment shelf!
    upper_slope_blend = smoothstep(1.00, 1.65, d_norm_outer)
    natural_bank_z = stream_z_eff * (1.0 - upper_slope_blend) + np.maximum(height_m, stream_bank_min_z) * upper_slope_blend
    stream_channel_z = np.where(d_norm <= 1.0, stream_bed_profile, np.maximum(stream_bank_min_z, natural_bank_z))

    # Pool cross-section with outer 4.5-7.0 m shallow cobble & aquatic-flora shelf (0.25-0.85 m depth):
    #   pool_r in [0.88, 1.00] (~6.5 m wide ring around 65 m avg radius): gentle 0.25-0.80 m cobble/lily shelf
    #   pool_r in [0.00, 0.88]: deepens smoothly from 0.80 m to 2.40 m center basin
    pool_shelf_frac = 0.115  # ~6.7-8.5 m outer shelf band around pool rim
    pool_from_shore = np.clip((1.0 - pool_r) / pool_shelf_frac, 0.0, 1.0)
    pool_deep_t = np.clip((1.0 - pool_shelf_frac - pool_r) / max(1.0 - pool_shelf_frac, 0.1), 0.0, 1.0)
    shelf_depth_p = (
        shelf_depth_min_m * smoothstep(0.0, 0.16, pool_from_shore)
        + (shelf_depth_max_m - 0.06 - shelf_depth_min_m) * (smoothstep(0.10, 0.95, pool_from_shore) ** 0.85)
    )
    basin_depth_p = shelf_depth_p + (pool_bed_depth - shelf_depth_p) * smoothstep(0.0, 0.72, pool_deep_t)
    waterline_taper_p = 1.0 - smoothstep(0.975, 1.005, pool_r)
    pool_bed_profile = pool_water_z - basin_depth_p * waterline_taper_p
    pool_bank_rise = pool_water_z + (bank_rise_m + 0.15) * smoothstep(1.0, 1.48, pool_r)
    pool_channel_z = np.where(pool_r <= 1.0, pool_bed_profile, pool_bank_rise)

    # Blend smoothly from carved channel into surrounding terrain with organic outer taper
    in_stream_wet = d_norm <= 1.05
    in_pool_wet = pool_r <= 1.05
    stream_carve_w = 1.0 - smoothstep(1.22, 2.55, d_norm_outer)
    pool_carve_w = 1.0 - smoothstep(1.25, 2.05, pool_r)

    # Gently support low banks without creating a levee bump on outer flats
    h_stream = np.maximum(height_m, stream_bank_min_z) * (1.0 - stream_carve_w) + stream_channel_z * stream_carve_w
    # Outside d_norm > 1.85, restore natural terrain height cleanly
    outer_restore = smoothstep(1.55, 2.45, d_norm_outer)
    h_stream = h_stream * (1.0 - outer_restore) + height_m * outer_restore

    h_pool_floor = np.maximum(h_stream, pool_bank_rise)
    outer_restore_p = smoothstep(1.42, 2.05, pool_r)
    h_combined = (h_pool_floor * (1.0 - pool_carve_w) + pool_channel_z * pool_carve_w) * (1.0 - outer_restore_p) + h_stream * outer_restore_p

    # Keep stream-to-pool inlet & outlet junctions completely open (no separating dam)
    wet_overlap = in_stream_wet & in_pool_wet
    h_combined = np.where(wet_overlap, np.minimum(stream_bed_profile, pool_bed_profile), h_combined)
    h_combined = np.where(d_norm <= 1.0, np.minimum(h_combined, stream_bed_profile), h_combined)
    h_combined = np.where(pool_r <= 1.0, np.minimum(h_combined, pool_bed_profile), h_combined)

    # Gentle localized bank smoothing (sigma=1.5) along waterway banks for silky natural riverbanks
    waterway_smooth_mask = np.clip(
        (1.0 - smoothstep(1.30, 2.65, d_norm_outer)) + (1.0 - smoothstep(1.25, 2.05, pool_r)),
        0.0,
        1.0,
    )
    h_bank_smooth = gaussian_filter(h_combined, sigma=1.5)
    height_m = h_combined * (1.0 - 0.68 * waterway_smooth_mask) + h_bank_smooth * (0.68 * waterway_smooth_mask)
    # Preserve exact center trough depth (-1.75..-2.10 m stream, -2.40 m pool) and guarantee zero interior pokes
    height_m = np.where(d_norm <= 0.40, np.minimum(height_m, stream_bed_profile), height_m)
    height_m = np.where(pool_r <= 0.50, np.minimum(height_m, pool_bed_profile), height_m)
    height_m = np.where(d_norm <= 0.94, np.minimum(height_m, stream_z_carve - 0.22), height_m)
    height_m = np.where(pool_r <= 0.94, np.minimum(height_m, pool_water_z - 0.22), height_m)

    # 9b. Buildable Clearing Slope Guard (EC-20, LINT-ART-10):
    # Ensure locked Future Village Clearing, East Poolside Meadow, and Upper/Lower Mountain Bench
    # flat cores remain genuinely buildable (mean slope <= 4.5 deg, p95 <= 6.0 deg) without disturbing
    # steep risers, surrounding slopes, or carved waterways.
    gy_pre, gx_pre = np.gradient(height_m, spacing_m)
    slope_pre_deg = np.degrees(np.arctan(np.sqrt(gx_pre * gx_pre + gy_pre * gy_pre)))
    dry_clearing_guard = smoothstep(1.30, 1.75, d_norm) * smoothstep(1.18, 1.48, pool_r)
    # Separate bench terrace flats from the steep riser between lower (52m) and upper (80m) benches
    bench_flat_core = (
        np.maximum(
            lower_bench_mask * (1.0 - smoothstep(0.15, 0.55, upper_bench_mask)),
            upper_bench_mask,
        )
        * (1.0 - smoothstep(7.5, 13.0, slope_pre_deg))
    )
    valley_clearing_core = (
        np.maximum(village_mask, east_meadow_mask)
        * (1.0 - smoothstep(14.5, 22.0, height_m))
        * (1.0 - smoothstep(7.5, 13.0, slope_pre_deg))
    )
    clearing_smooth_w = np.clip(
        np.maximum(valley_clearing_core, bench_flat_core) * dry_clearing_guard,
        0.0,
        1.0,
    )
    clearing_smooth_w = gaussian_filter(clearing_smooth_w, sigma=3.5)
    h_clear_smooth = gaussian_filter(height_m, sigma=9.0)
    height_m = height_m * (1.0 - 0.65 * clearing_smooth_w) + h_clear_smooth * (0.65 * clearing_smooth_w)
    # Re-enforce exact waterway bed below waterline after clearing blend
    height_m = np.where(d_norm <= 0.94, np.minimum(height_m, stream_z_carve - 0.22), height_m)
    height_m = np.where(pool_r <= 0.94, np.minimum(height_m, pool_water_z - 0.22), height_m)

    # Clamp to physical envelope [-4 m, 240 m]
    height_m = np.clip(height_m, -4.0, 240.0)

    # Convert meters to UE5 16-bit grayscale (ZScale = 100.0 -> 32768 = 0 m, 128 units/m)
    zero_u16 = float(vars_cfg["u16ZeroElevation"])
    units_per_m = float(vars_cfg["u16UnitsPerMeter"])
    assert abs(z_scale - 100.0) < 1e-4, "Expected ZScale=100.0"
    height_u16 = np.clip(np.round(zero_u16 + height_m * units_per_m), 0, 65535).astype(np.uint16)

    # 10. Compute 5 Enriched Normalized 8-bit Biome Weightmasks (VR-P0-03: Lush Valley & Wooded Slopes!)
    gy, gx = np.gradient(height_m, spacing_m)
    slope_deg = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))

    # Organic biome patch noise so woodland loam & sunlit golden-green meadow weave naturally across hills
    biome_patch = 0.5 + 0.5 * fbm_2d(shape, [(10, 0.48), (24, 0.32), (56, 0.20)], rng)
    shore_jitter = 1.0 + 0.08 * macro_noise + 0.04 * detail_noise

    # Streambed: strictly wet channel + minimal waterline cobble rim (eliminates wide tan embankment scar!)
    upper_tight = smoothstep(14.0, 48.0, stream_z_eff)
    sb_inner = stream_half_w * (0.72 - 0.14 * upper_tight)
    sb_outer = stream_half_w * (1.04 - 0.14 * upper_tight) * shore_jitter
    w_streambed = np.clip(
        np.maximum(
            1.0 - smoothstep(sb_inner, sb_outer, stream_dist),
            1.0 - smoothstep(0.84, 1.05 * shore_jitter, pool_r),
        ),
        0.0,
        1.0,
    )
    # Keep dry banks above waterline completely free of tan cobble bleed!
    w_streambed *= 1.0 - smoothstep(stream_z_eff + 0.25, stream_z_eff + 0.95, height_m)

    # Rock: crisp stratified golden-ochre sandstone ONLY on genuinely steep cliff faces (>29 deg) &
    # rugged high summit crags (>192 m, ridge_noise > 0.58) — keeps outer ridges & rim slopes lush mountain forest!
    w_rock = np.clip(
        np.maximum(
            smoothstep(29.0, 42.0, slope_deg),
            smoothstep(188.0, 224.0, height_m) * smoothstep(0.52, 0.82, ridge_noise),
        ),
        0.0,
        1.0,
    )
    # Suppress rock paint along stream banks (d_norm < 2.2) unless genuinely vertical cliff (>42 deg)
    # -> 100% eliminates the vertical tan scar beside the upper mountain stream!
    stream_bank_guard = 1.0 - smoothstep(1.05, 2.25, d_norm)
    w_rock *= 1.0 - stream_bank_guard * (1.0 - smoothstep(40.0, 48.0, slope_deg))
    w_rock *= 1.0 - 0.90 * w_streambed

    # Bench: open flat Upper & Lower NW Sect Plateau (40-92 m, slope < 15 deg) with clear readable highland clearing
    bench_zone = np.clip(lower_bench_mask + upper_bench_mask, 0.0, 1.0)
    w_bench = (
        bench_zone
        * smoothstep(38.0, 46.0, height_m)
        * (1.0 - smoothstep(86.0, 98.0, height_m))
        * (1.0 - smoothstep(10.0, 17.0, slope_deg))
    )
    w_bench *= (1.0 - w_streambed) * (1.0 - w_rock)

    # Meadow: lush sunlit golden-green turf dominating BOTH the broad valley floor / East Poolside Meadow
    # AND weaving organically up wooded hillsides & high mountain saddles (matching ART-001-002-007-ABC.jpg Option C!)
    valley_clearing = np.clip(village_mask + east_meadow_mask, 0.0, 1.0)
    low_valley_floor = (1.0 - smoothstep(18.0, 38.0, height_m)) * (1.0 - smoothstep(15.0, 26.0, slope_deg))
    # Lush grassy mountain slopes & sunlit green alpine ridges (up to 215 m wherever slope < 30 deg!)
    hillside_grass = (
        (1.0 - smoothstep(195.0, 232.0, height_m))
        * (1.0 - smoothstep(20.0, 32.0, slope_deg))
        * (0.48 + 0.38 * biome_patch)
    )
    # Lush grassy riverbanks hugging right outside the waterline (zero tan scar!)
    lush_stream_banks = (
        smoothstep(0.92, 1.15, d_norm)
        * (1.0 - smoothstep(1.90, 3.60, d_norm))
        * (1.0 - smoothstep(28.0, 40.0, slope_deg))
        * 0.80
    )
    w_meadow = np.clip(
        np.maximum.reduce([
            valley_clearing * (1.0 - smoothstep(15.0, 24.0, height_m)) * (1.0 - smoothstep(12.0, 20.0, slope_deg)),
            low_valley_floor * (0.74 + 0.22 * biome_patch),
            hillside_grass,
            lush_stream_banks,
        ]),
        0.0,
        1.0,
    )
    w_meadow *= (1.0 - w_streambed) * (1.0 - w_rock) * (1.0 - w_bench * 0.78)

    # Woodland: rich shaded forest loam + leaf litter weaving organically with green Meadow understory
    # on wooded mid-slopes & humid hydraulic erosion gullies (flow_mask + cavity_mask)
    woodland_rem = np.clip(1.0 - (w_streambed + w_rock + w_bench + w_meadow), 0.0, 1.0)
    gully_moisture = np.clip(0.55 * flow_mask + 0.45 * cavity_mask, 0.0, 1.0)
    woodland_pockets = (
        smoothstep(10.0, 28.0, height_m)
        * (1.0 - smoothstep(195.0, 235.0, height_m))
        * (1.0 - smoothstep(24.0, 36.0, slope_deg))
        * (0.24 + 0.30 * (1.0 - biome_patch) + 0.34 * gully_moisture)
        * (1.0 - 0.88 * valley_clearing)
        * (1.0 - 0.75 * w_bench)
        * (1.0 - w_streambed)
        * (1.0 - w_rock)
    )
    w_rock = np.clip(w_rock + 0.22 * talus_mask * smoothstep(18.0, 32.0, slope_deg) * (1.0 - w_streambed), 0.0, 1.0)
    w_woodland = np.clip(np.maximum(woodland_rem, woodland_pockets), 0.0, 1.0)
    w_woodland *= 1.0 - 0.85 * valley_clearing * (1.0 - smoothstep(13.0, 20.0, height_m))
    w_woodland *= 1.0 - 0.72 * w_bench

    # Boost Bench slightly on the flat plateau core so Bench reads crisply above 50% on the two sect terraces
    w_bench = np.clip(w_bench * 1.45, 0.0, 1.0) * (1.0 - w_streambed) * (1.0 - w_rock)

    # Smooth biome weight transitions slightly (sigma=1.3 m) for zero pixel stepping at 1 m Landscape resolution
    w_meadow = gaussian_filter(w_meadow, sigma=1.3)
    w_bench = gaussian_filter(w_bench, sigma=1.3)
    w_rock = gaussian_filter(w_rock, sigma=1.1)
    w_woodland = gaussian_filter(w_woodland, sigma=1.3)
    w_streambed = gaussian_filter(w_streambed, sigma=0.9)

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

    # Auxiliary terrain analysis masks:
    #   - ClearingTurf (EC-20, LINT-ART-10): smooth calm-clearing mask over Future Village Clearing,
    #     East Poolside Meadow, and Upper/Lower Mountain Bench flat buildable footprints (mean slope <= 4.5 deg, p95 <= 6.0 deg)
    #   - Puddle (EC-18, ART-010): reflective rain-puddle depression mask across low-slope meadow & clearing hollows
    #   - Flow, Cavity, Talus (DEC-056): gully moisture, concavity, and talus scree analysis masks
    flat_slope_gate = 1.0 - smoothstep(4.2, 6.8, slope_deg)
    dry_mask = smoothstep(1.22, 1.65, d_norm) * smoothstep(1.14, 1.42, pool_r) * (1.0 - smoothstep(0.10, 0.35, w_streambed))
    # Organic edge feathering so tall meadow grass transitions naturally into calmer clearing turf
    edge_organic = 0.88 + 0.24 * biome_patch
    village_clear = smoothstep(0.28, 0.72, village_mask * edge_organic) * (1.0 - smoothstep(14.5, 20.0, height_m))
    east_clear = smoothstep(0.28, 0.72, east_meadow_mask * edge_organic) * (1.0 - smoothstep(14.5, 20.0, height_m))
    bench_clear = (
        np.maximum(
            smoothstep(0.32, 0.74, lower_bench_mask * (1.0 - smoothstep(0.18, 0.52, upper_bench_mask))),
            smoothstep(0.32, 0.74, upper_bench_mask),
        )
        * smoothstep(44.0, 49.0, height_m)
        * (1.0 - smoothstep(84.0, 90.0, height_m))
    )
    clearing_turf_raw = np.maximum.reduce([village_clear, east_clear, bench_clear]) * flat_slope_gate * dry_mask
    clearing_turf_mask = np.clip(gaussian_filter(clearing_turf_raw, sigma=2.2), 0.0, 1.0)
    # Hard-suppress ClearingTurf wherever local slope > 6.2 deg so LINT-ART-10 clearing footprint stays strictly buildable
    clearing_turf_mask *= 1.0 - smoothstep(5.4, 6.4, slope_deg)
    clearing_turf_mask = np.clip(clearing_turf_mask, 0.0, 1.0).astype(np.float32)

    # Rain puddle depression mask (ART-010, EC-18): low-slope meadow/clearing depressions + organic patch basins
    puddle_patch = 0.5 + 0.5 * fbm_2d(shape, [(28, 0.45), (64, 0.35), (128, 0.20)], rng)
    h_puddle_ref = gaussian_filter(height_m, sigma=9.0)
    local_concavity = np.clip((h_puddle_ref - height_m) / 0.65 + 0.35, 0.0, 1.0)
    puddle_slope_gate = 1.0 - smoothstep(4.5, 7.5, slope_deg)
    puddle_zone = np.clip(w_meadow + 0.85 * w_bench + 0.45 * clearing_turf_mask, 0.0, 1.0)
    puddle_raw = (
        puddle_zone
        * puddle_slope_gate
        * dry_mask
        * (1.0 - smoothstep(88.0, 108.0, height_m))
        * smoothstep(0.42, 0.78, 0.55 * puddle_patch + 0.45 * local_concavity)
    )
    puddle_mask = np.clip(gaussian_filter(puddle_raw, sigma=1.4), 0.0, 1.0).astype(np.float32)

    for aux_name, aux_field in (
        ("T_HomeValley_Mask_ClearingTurf.png", clearing_turf_mask),
        ("T_HomeValley_Mask_Puddle.png", puddle_mask),
        ("T_HomeValley_Mask_Flow.png", flow_mask),
        ("T_HomeValley_Mask_Cavity.png", cavity_mask),
        ("T_HomeValley_Mask_Talus.png", talus_mask),
    ):
        aux_u8 = np.clip(np.round(aux_field * 255.0), 0, 255).astype(np.uint8)
        Image.fromarray(aux_u8, mode="L").save(output_dir / aux_name, format="PNG")

    # World-aligned 2D Stream FlowMap derived from Catmull-Rom spline tangents
    # DEC-056: Staged strictly inside Staging/Terrain/ (ARCH-004 owned; zero writes to Staging/Textures/)
    flowmap_out = output_dir / "T_Water_FlowMap.png"
    generate_stream_flowmap(
        vars_cfg["streamWaypointsMeters"],
        pool_cfg,
        half_extent_m=half_extent_m,
        output_path=flowmap_out,
        size=1024,
    )

    # Compute steep-slope FFT power ratio (6-14 m wavelengths on 25-55 deg slopes)
    fft_ratio, fft_peak_wl, fft_spectrum = compute_steep_slope_fft_ratio(height_m, slope_deg, spacing_m)

    # LINT-ART-10 metrics: buildable clearing slopes & steep-slope gully micro-relief
    clear_core = clearing_turf_mask >= 0.75
    clearing_mean_slope = float(slope_deg[clear_core].mean()) if np.any(clear_core) else 0.0
    clearing_p95_slope = float(np.percentile(slope_deg[clear_core], 95.0)) if np.any(clear_core) else 0.0
    gully_hp = height_m - gaussian_filter(height_m, sigma=8.0)
    steep_gully_mask = (slope_deg > 16.0) & (clearing_turf_mask < 0.10) & (d_norm > 1.8) & (pool_r > 1.5)
    gully_relief_std_m = float(np.std(gully_hp[steep_gully_mask])) if np.any(steep_gully_mask) else 0.0
    gully_relief_p95_m = float(np.percentile(np.abs(gully_hp[steep_gully_mask]), 95.0)) if np.any(steep_gully_mask) else 0.0

    # Stream center, shallow cobble shelf, & Natural Pool depth telemetry
    # Evaluate strictly along playable stream centerline (d <= 1.5 m, X in [-700, 560])
    center_mask = (stream_dist <= 1.5) & (world_x >= -700.0) & (world_x <= 560.0) & (pool_r > 1.05)
    center_depths_cm = (stream_z[center_mask] - height_m[center_mask]) * 100.0
    # Shallow cobble shelf depth along outer 3.5-7.0 m shoreline band of playable stream
    shelf_band_mask = (
        (dist_from_shore_s >= 1.5)
        & (dist_from_shore_s <= shelf_w_stream)
        & (world_x >= -700.0)
        & (world_x <= 560.0)
        & (pool_r > 1.05)
    )
    shelf_depths_m = (stream_z_eff[shelf_band_mask] - height_m[shelf_band_mask]) if np.any(shelf_band_mask) else np.array([0.0])
    # Pool center depth at (-340 m, +210 m)
    pool_center_mask = pool_r <= 0.10
    pool_depths_cm = (pool_water_z - height_m[pool_center_mask]) * 100.0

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
        "east_poolside_meadow_min_m": round(float(height_m[(east_meadow_mask > 0.7) & (pool_r > 1.25)].min()), 2),
        "east_poolside_meadow_max_m": round(float(height_m[(east_meadow_mask > 0.7) & (pool_r > 1.25)].max()), 2),
        "lower_bench_mean_m": round(float(height_m[(lower_bench_mask > 0.7) & (upper_bench_mask < 0.2)].mean()), 2),
        "upper_bench_mean_m": round(float(height_m[upper_bench_mask > 0.7].mean()), 2),
        "clearing_turf_coverage_pct": round(float(clear_core.mean() * 100.0), 2),
        "clearing_mean_slope_deg": round(clearing_mean_slope, 2),
        "clearing_p95_slope_deg": round(clearing_p95_slope, 2),
        "gully_relief_std_m": round(gully_relief_std_m, 3),
        "gully_relief_p95_m": round(gully_relief_p95_m, 3),
        "puddle_coverage_pct": round(float((puddle_mask > 0.35).mean() * 100.0), 2),
        "steep_slope_fft_6_14m_ratio": round(float(fft_ratio), 3),
        "steep_slope_fft_peak_wavelength_m": round(float(fft_peak_wl), 2),
        "stream_center_depth_min_cm": round(float(center_depths_cm.min()), 1),
        "stream_center_depth_mean_cm": round(float(center_depths_cm.mean()), 1),
        "stream_center_depth_max_cm": round(float(center_depths_cm.max()), 1),
        "stream_cobble_shelf_mean_m": round(float(shelf_depths_m.mean()), 2),
        "stream_cobble_shelf_p10_p90_m": [
            round(float(np.percentile(shelf_depths_m, 10.0)), 2),
            round(float(np.percentile(shelf_depths_m, 90.0)), 2),
        ],
        "natural_pool_center_depth_cm": round(float(pool_depths_cm.max()), 1),
        "mask_coverage_pct": {
            "Meadow": round(float((masks_u8[0] > 127).mean() * 100.0), 2),
            "Bench": round(float((masks_u8[1] > 127).mean() * 100.0), 2),
            "Rock": round(float((masks_u8[2] > 127).mean() * 100.0), 2),
            "Woodland": round(float((masks_u8[3] > 127).mean() * 100.0), 2),
            "Streambed": round(float((masks_u8[4] > 127).mean() * 100.0), 2),
        },
    }

    if preview_out is not None:
        render_diagnostic_preview(
            preview_out=preview_out,
            height_m=height_m,
            slope_deg=slope_deg,
            world_x=world_x,
            world_y=world_y,
            stream_z=stream_z_eff,
            stream_dist=stream_dist,
            stream_half_w=stream_half_w,
            pool_r=pool_r,
            pool_cfg=pool_cfg,
            fft_spectrum=fft_spectrum,
            stats=stats,
            w_norm=w_norm,
            clearing_turf_mask=clearing_turf_mask,
            puddle_mask=puddle_mask,
            flow_mask=flow_mask,
            cavity_mask=cavity_mask,
        )
    return stats


def compute_steep_slope_fft_ratio(
    height_m: np.ndarray,
    slope_deg: np.ndarray,
    spacing_m: float,
) -> Tuple[float, float, Tuple[np.ndarray, np.ndarray]]:
    """Measure max/median radial FFT power ratio in 6-14 m spatial wavelengths on steep slopes (25-55 deg).

    Subtracts a smooth local trend (sigma=6 m) on high-slope tiles so the spectrum isolates
    periodic slope micro-relief (such as artificial horizontal contour striping) rather than macro gradient.
    """
    highpass = height_m - gaussian_filter(height_m, sigma=6.0)
    steep_mask = (slope_deg >= 25.0) & (slope_deg <= 55.0)

    # Sample overlapping 128x128 tiles with substantial steep-slope coverage
    tile = 128
    stride = 96
    h, w = height_m.shape
    hann_1d = np.hanning(tile).astype(np.float32)
    win = np.outer(hann_1d, hann_1d)

    fy = np.fft.fftfreq(tile, d=spacing_m)
    fx = np.fft.fftfreq(tile, d=spacing_m)
    fxx, fyy = np.meshgrid(fx, fy)
    freq_mag = np.sqrt(fxx * fxx + fyy * fyy)

    # Radial frequency bins covering wavelengths 4 m .. 32 m (freq 1/32 .. 1/4 cycles/m)
    bin_edges = np.linspace(1.0 / 32.0, 1.0 / 4.0, 48)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])
    power_accum = np.zeros((tile, tile), dtype=np.float64)
    tile_count = 0

    for r0 in range(0, h - tile + 1, stride):
        for c0 in range(0, w - tile + 1, stride):
            sm = steep_mask[r0 : r0 + tile, c0 : c0 + tile]
            if float(sm.mean()) < 0.25:
                continue
            patch = highpass[r0 : r0 + tile, c0 : c0 + tile] * sm.astype(np.float32)
            patch = (patch - patch.mean()) * win
            power_accum += np.abs(np.fft.fft2(patch)) ** 2
            tile_count += 1

    if tile_count == 0:
        return 1.0, 10.0, (1.0 / bin_centers, np.ones_like(bin_centers))

    mean_power = power_accum / float(tile_count)
    radial_power = np.zeros(len(bin_centers), dtype=np.float64)
    for bi in range(len(bin_centers)):
        bmask = (freq_mag >= bin_edges[bi]) & (freq_mag < bin_edges[bi + 1])
        if np.any(bmask):
            radial_power[bi] = float(mean_power[bmask].mean())
    wavelengths = 1.0 / bin_centers

    # Remove smooth natural 1/f^beta terrain continuum via log-linear regression across 4-32 m
    # so periodic narrowband slope striping (e.g. legacy 1.45*sin(2*pi*h/9.0)) stands out sharply
    # while organic broadband geological relief stays ~1.0-2.2x (< 3.0x limit).
    log_f = np.log(bin_centers)
    log_p = np.log(np.maximum(radial_power, 1e-18))
    slope_fit, intercept_fit = np.polyfit(log_f, log_p, 1)
    continuum = np.exp(slope_fit * log_f + intercept_fit)
    norm_power = radial_power / np.maximum(continuum, 1e-18)

    band_mask = (wavelengths >= 6.0) & (wavelengths <= 14.0)
    band_power = norm_power[band_mask]
    band_wl = wavelengths[band_mask]
    med = max(float(np.median(band_power)), 1e-12)
    peak_idx = int(np.argmax(band_power))
    ratio = float(band_power[peak_idx] / med)
    peak_wl = float(band_wl[peak_idx])
    return ratio, peak_wl, (wavelengths, norm_power)


def render_diagnostic_preview(
    preview_out: Path,
    height_m: np.ndarray,
    slope_deg: np.ndarray,
    world_x: np.ndarray,
    world_y: np.ndarray,
    stream_z: np.ndarray,
    stream_dist: np.ndarray,
    stream_half_w: np.ndarray,
    pool_r: np.ndarray,
    pool_cfg: dict,
    fft_spectrum: Tuple[np.ndarray, np.ndarray],
    stats: Dict[str, object],
    w_norm: np.ndarray | None = None,
    clearing_turf_mask: np.ndarray | None = None,
    puddle_mask: np.ndarray | None = None,
    flow_mask: np.ndarray | None = None,
    cavity_mask: np.ndarray | None = None,
) -> None:
    """Render 2x2 v0.1.1 diagnostic sheet (Jiangnan biome+clearing+puddle hillshade, gullies zoom, cobble-shelf profiles, FFT)."""
    preview_out.parent.mkdir(parents=True, exist_ok=True)
    res = height_m.shape[0]
    W, H = 1600, 1200
    canvas = Image.new("RGB", (W, H), (22, 24, 28))
    draw = ImageDraw.Draw(canvas)

    # Panel 1 (Top-Left): Full Valley Biome-Tinted Hillshade + ClearingTurf/Puddle/Water Overlay (540x540)
    sub = height_m[::3, ::3]
    gy, gx = np.gradient(sub, 3.0)
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    shade = np.clip((nx * -0.45 + ny * 0.55 + nz * 0.70) / nlen, 0.20, 1.0)
    if w_norm is not None:
        # DEC-055 Family 1 Option A: Sunlit Jiangnan Limestone & Jade Stream
        ws = w_norm[:, ::3, ::3]
        biome_cols = np.array([
            [98.0, 134.0, 64.0],    # Meadow: olive-emerald valley turf
            [138.0, 148.0, 92.0],   # Bench: highland upland meadow-limestone
            [168.0, 162.0, 148.0],  # Rock: weathered buff-grey Jiangnan limestone
            [74.0, 92.0, 58.0],     # Woodland: mossy forest loam
            [162.0, 152.0, 132.0],  # Streambed: pale-grey/ochre cobbles
        ], dtype=np.float32)
        base_rgb = np.tensordot(ws, biome_cols, axes=([0], [0]))
        r_ch = np.clip(base_rgb[:, :, 0] * shade * 1.15, 0, 255)
        g_ch = np.clip(base_rgb[:, :, 1] * shade * 1.15, 0, 255)
        b_ch = np.clip(base_rgb[:, :, 2] * shade * 1.15, 0, 255)
    else:
        h_norm = np.clip((sub + 4.0) / 244.0, 0.0, 1.0)
        r_ch = np.clip((95 + 135 * h_norm) * shade, 0, 255)
        g_ch = np.clip((125 + 80 * h_norm - 35 * (h_norm ** 2)) * shade, 0, 255)
        b_ch = np.clip((72 + 55 * h_norm) * shade, 0, 255)
    if clearing_turf_mask is not None:
        ct_sub = clearing_turf_mask[::3, ::3]
        # Subtle warm sunlit highlight on flat ClearingTurf (>= 0.75) & cyan tint on Puddle hollows
        ct_tint = np.clip((ct_sub - 0.50) * 2.0, 0.0, 1.0) * 0.25
        r_ch = np.clip(r_ch * (1.0 - ct_tint) + 195.0 * ct_tint, 0, 255)
        g_ch = np.clip(g_ch * (1.0 - ct_tint) + 215.0 * ct_tint, 0, 255)
        b_ch = np.clip(b_ch * (1.0 - ct_tint) + 125.0 * ct_tint, 0, 255)
    if puddle_mask is not None:
        pd_sub = puddle_mask[::3, ::3] > 0.45
        r_ch = np.where(pd_sub, r_ch * 0.65 + 45.0, r_ch)
        g_ch = np.where(pd_sub, g_ch * 0.65 + 78.0, g_ch)
        b_ch = np.where(pd_sub, b_ch * 0.65 + 110.0, b_ch)
    wet_sub = (stream_dist[::3, ::3] <= stream_half_w[::3, ::3]) | (pool_r[::3, ::3] <= 1.0)
    r_ch = np.where(wet_sub, 34, r_ch)
    g_ch = np.where(wet_sub, 134, g_ch)
    b_ch = np.where(wet_sub, 146, b_ch)
    hill_rgb = np.stack([r_ch, g_ch, b_ch], axis=-1).astype(np.uint8)
    hill_img = Image.fromarray(np.flipud(hill_rgb), mode="RGB")
    hill_img = hill_img.resize((540, 540), Image.Resampling.BILINEAR)
    canvas.paste(hill_img, (30, 48))
    draw.text((30, 18), "1. v0.1.1 HOME VALLEY 2521x2521 HILLSHADE + CLEARING TURF + PUDDLES + JADE STREAM", fill=(240, 232, 215))

    # Panel 2 (Top-Right): Steep Slope Gullies + Flow/Cavity 1:1 Zoom (540x540 m around X=[+100..+640], Y=[+50..+590])
    c0 = int(100 + 1260)
    r0 = int(50 + 1260)
    crop = height_m[r0 : r0 + 540, c0 : c0 + 540]
    cy_g, cx_g = np.gradient(crop, 1.0)
    c_nx, c_ny, c_nz = -cx_g, -cy_g, np.ones_like(cx_g)
    c_len = np.sqrt(c_nx * c_nx + c_ny * c_ny + c_nz * c_nz) + 1e-6
    c_shade = np.clip((c_nx * -0.55 + c_ny * 0.45 + c_nz * 0.70) / c_len, 0.14, 1.0)
    if w_norm is not None:
        wc = w_norm[:, r0 : r0 + 540, c0 : c0 + 540]
        biome_cols = np.array([
            [98.0, 134.0, 64.0],
            [138.0, 148.0, 92.0],
            [168.0, 162.0, 148.0],
            [74.0, 92.0, 58.0],
            [162.0, 152.0, 132.0],
        ], dtype=np.float32)
        cb = np.tensordot(wc, biome_cols, axes=([0], [0]))
        if flow_mask is not None and cavity_mask is not None:
            gully_hi = np.clip(0.55 * flow_mask[r0 : r0 + 540, c0 : c0 + 540] + 0.45 * cavity_mask[r0 : r0 + 540, c0 : c0 + 540], 0.0, 1.0)
            cb[:, :, 0] *= 1.0 - 0.25 * gully_hi
            cb[:, :, 1] *= 1.0 - 0.12 * gully_hi
            cb[:, :, 2] *= 1.0 + 0.10 * gully_hi
        c_wet = stream_dist[r0 : r0 + 540, c0 : c0 + 540] <= stream_half_w[r0 : r0 + 540, c0 : c0 + 540]
        c_r = np.where(c_wet, 34, np.clip(cb[:, :, 0] * c_shade * 1.15, 0, 255)).astype(np.uint8)
        c_g = np.where(c_wet, 134, np.clip(cb[:, :, 1] * c_shade * 1.15, 0, 255)).astype(np.uint8)
        c_b = np.where(c_wet, 146, np.clip(cb[:, :, 2] * c_shade * 1.15, 0, 255)).astype(np.uint8)
    else:
        c_sdeg = slope_deg[r0 : r0 + 540, c0 : c0 + 540]
        c_r = np.clip((185 * c_shade + 35 * (c_sdeg > 25.0)), 0, 255).astype(np.uint8)
        c_g = np.clip((165 * c_shade), 0, 255).astype(np.uint8)
        c_b = np.clip((125 * c_shade), 0, 255).astype(np.uint8)
    crop_img = Image.fromarray(np.flipud(np.stack([c_r, c_g, c_b], axis=-1)), mode="RGB")
    canvas.paste(crop_img, (620, 48))
    draw.text((620, 18), "2. UPPER STREAM & NE ESCARPMENT 1:1 GULLY RELIEF ZOOM (540x540 m — Flow/Cavity Shading)", fill=(240, 232, 215))

    # Right sidebar metrics box
    sx0 = 1190
    draw.rectangle([sx0, 48, W - 25, 588], fill=(32, 35, 42), outline=(95, 102, 115))
    c_mean = float(stats.get("clearing_mean_slope_deg", 0.0))
    c_p95 = float(stats.get("clearing_p95_slope_deg", 0.0))
    lines = [
        "v0.1.1 TERRAIN METRICS",
        "----------------------",
        f"Grid: {stats['resolution']}x{stats['resolution']} (1.0 m)",
        f"Elev: {stats['height_min_m']}..{stats['height_max_m']} m",
        "",
        "DE-STRIPING (LINT-ART-05):",
        f"FFT 6-14m: {stats['steep_slope_fft_6_14m_ratio']}x (<3.0x)",
        f"  Status: {'PASS' if float(stats['steep_slope_fft_6_14m_ratio']) < 3.0 else 'FAIL'} (wl={stats['steep_slope_fft_peak_wavelength_m']}m)",
        "",
        "CLEARINGS & GULLIES (LINT-10):",
        f"Clearing Mean: {c_mean:.2f} deg (<=4.5)",
        f"Clearing P95:  {c_p95:.2f} deg (<=6.0)",
        f"  Status: {'PASS' if (c_mean <= 4.5 and c_p95 <= 6.0) else 'FAIL'}",
        f"Gully Std: {stats.get('gully_relief_std_m')} m",
        f"Gully P95: {stats.get('gully_relief_p95_m')} m",
        f"Puddle Area: {stats.get('puddle_coverage_pct')}%",
        "",
        "STREAM & COBBLE SHELF:",
        f"Center: {stats['stream_center_depth_min_cm']}..{stats['stream_center_depth_max_cm']} cm",
        f"Shelf Mean: {stats.get('stream_cobble_shelf_mean_m')} m",
        f"Shelf P10-90: {stats.get('stream_cobble_shelf_p10_p90_m')}",
        f"Pool Depth: {stats['natural_pool_center_depth_cm']} cm (>=220)",
        "",
        "MEADOWS & BENCHES:",
        f"Village: {stats['village_clearing_mean_m']} m",
        f"East Mdw: {stats['east_poolside_meadow_mean_m']} m",
        f"Benches: {stats['lower_bench_mean_m']}/{stats['upper_bench_mean_m']} m",
        "",
        "BIOMES (>50%):",
        f"Mdw:{stats['mask_coverage_pct']['Meadow']}% Wd:{stats['mask_coverage_pct']['Woodland']}%",
        f"Rk:{stats['mask_coverage_pct']['Rock']}% Bn:{stats['mask_coverage_pct']['Bench']}% Sb:{stats['mask_coverage_pct']['Streambed']}%",
    ]
    for li, txt in enumerate(lines):
        col = (140, 235, 165) if "PASS" in txt else ((245, 110, 110) if "FAIL" in txt else (235, 228, 212))
        draw.text((sx0 + 14, 56 + li * 16), txt, fill=col)

    # Panel 3 (Bottom-Left): Stream & Pool Cross-Section Profiles (740x520)
    px, py, pw, ph = 30, 635, 740, 520
    draw.rectangle([px, py, px + pw, py + ph], fill=(28, 31, 38), outline=(95, 102, 115))
    draw.text((px, py - 24), "3. CARVED STREAM (X=-145m, Y=105m) & NATURAL POOL (X=-340m, Y=210m) PROFILES", fill=(240, 232, 215))

    # Top half: Stream cross-section at X = -145 m, Y = 105 m +- 65 m
    col_s = int(-145 + 1260)
    r_mid_s = int(105 + 1260)
    ys_slice = np.arange(r_mid_s - 65, r_mid_s + 66)
    h_slice_s = height_m[ys_slice, col_s]
    wz_s = float(stream_z[r_mid_s, col_s])
    z_lo_s, z_hi_s = wz_s - 3.0, wz_s + 5.0

    def map_pt_s(idx: int, zval: float) -> Tuple[int, int]:
        x_p = px + 40 + int((idx / float(len(ys_slice) - 1)) * (pw - 70))
        y_p = py + 230 - int(((zval - z_lo_s) / (z_hi_s - z_lo_s)) * 185)
        return x_p, max(py + 20, min(py + 250, y_p))

    # Water surface line
    wy_s = map_pt_s(0, wz_s)[1]
    draw.line([(px + 40, wy_s), (px + pw - 30, wy_s)], fill=(70, 175, 230), width=2)
    draw.text((px + 46, wy_s - 15), f"Water Surface Z={wz_s:.1f}m (Trough depth={(wz_s - h_slice_s.min())*100:.0f}cm)", fill=(120, 210, 250))
    pts_s = [map_pt_s(i, float(h_slice_s[i])) for i in range(len(ys_slice))]
    draw.line(pts_s, fill=(230, 185, 105), width=3)

    # Bottom half: Natural Pool cross-section at X = -340 m, Y = 210 m +- 130 m
    col_p = int(float(pool_cfg["centerX"]) + 1260)
    r_mid_p = int(float(pool_cfg["centerY"]) + 1260)
    ys_pool = np.arange(r_mid_p - 130, r_mid_p + 131)
    h_slice_p = height_m[ys_pool, col_p]
    wz_p = float(pool_cfg["waterSurfaceZ"])
    z_lo_p, z_hi_p = wz_p - 3.2, wz_p + 7.5

    def map_pt_p(idx: int, zval: float) -> Tuple[int, int]:
        x_p = px + 40 + int((idx / float(len(ys_pool) - 1)) * (pw - 70))
        y_p = py + 495 - int(((zval - z_lo_p) / (z_hi_p - z_lo_p)) * 195)
        return x_p, max(py + 280, min(py + 505, y_p))

    wy_p = map_pt_p(0, wz_p)[1]
    draw.line([(px + 40, wy_p), (px + pw - 30, wy_p)], fill=(70, 175, 230), width=2)
    draw.text((px + 46, wy_p - 15), f"Natural Pool Z={wz_p:.1f}m (Bed={h_slice_p.min():.2f}m, Depth={(wz_p - h_slice_p.min())*100:.0f}cm) -> East Meadow", fill=(120, 210, 250))
    pts_p = [map_pt_p(i, float(h_slice_p[i])) for i in range(len(ys_pool))]
    draw.line(pts_p, fill=(145, 220, 130), width=3)

    # Panel 4 (Bottom-Right): Steep-Slope Radial FFT Spectrum (770x520)
    fx0, fy0, fw, fh = 805, 635, 770, 520
    draw.rectangle([fx0, fy0, fx0 + fw, fy0 + fh], fill=(28, 31, 38), outline=(95, 102, 115))
    draw.text((fx0, fy0 - 24), "4. STEEP-SLOPE (25-55 deg) RADIAL FFT POWER SPECTRUM (6-14 m Band Highlighted)", fill=(240, 232, 215))

    wls, pwr = fft_spectrum
    order = np.argsort(wls)
    wls_s = wls[order]
    pwr_s = np.log10(np.maximum(pwr[order], 1e-12))
    p_lo, p_hi = float(pwr_s.min()) - 0.5, float(pwr_s.max()) + 0.5

    # Highlight 6-14 m wavelength band
    def map_fft(wl: float, lp: float) -> Tuple[int, int]:
        tx = (wl - 4.0) / 28.0
        ty = (lp - p_lo) / max(p_hi - p_lo, 1e-3)
        return fx0 + 45 + int(tx * (fw - 75)), fy0 + fh - 45 - int(ty * (fh - 85))

    x6, _ = map_fft(6.0, p_lo)
    x14, _ = map_fft(14.0, p_lo)
    draw.rectangle([x6, fy0 + 35, x14, fy0 + fh - 45], fill=(45, 58, 48))
    draw.text((x6 + 6, fy0 + 42), "6-14 m band (<3.0x limit)", fill=(140, 235, 165))
    f_pts = [map_fft(float(wls_s[i]), float(pwr_s[i])) for i in range(len(wls_s))]
    draw.line(f_pts, fill=(245, 175, 95), width=3)
    for tick_wl in (4, 6, 8, 10, 12, 14, 18, 24, 30):
        tx, _ = map_fft(float(tick_wl), p_lo)
        draw.text((tx - 8, fy0 + fh - 32), f"{tick_wl}m", fill=(195, 195, 200))

    canvas.save(preview_out, format="PNG")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Home Valley 16-bit heightmap and 5 biome masks.")
    parser.add_argument("--config", default="ArtSource/Terrain/HomeValley.vars.json", help="Terrain vars JSON")
    parser.add_argument("--bounds", default="Content/Data/ValleyBounds.json", help="ValleyBounds JSON")
    parser.add_argument("--terrain", default="ArtSource/Terrain/HomeValley.terrain", help="Gaea 2 terrain template")
    parser.add_argument("--output", default="Staging/Terrain", help="Output staging directory")
    parser.add_argument("--seed", type=int, default=None, help="Optional deterministic seed override")
    parser.add_argument("--use-gaea", action="store_true", help="Attempt Gaea 2 Swarm build first")
    parser.add_argument(
        "--preview-out",
        default=None,
        help="Optional gitignored diagnostic preview PNG path (e.g. Saved/Previews/Terrain/ART-001-trough-slope.png)",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    vars_path = Path(args.config) if Path(args.config).is_absolute() else repo_root / args.config
    bounds_path = Path(args.bounds) if Path(args.bounds).is_absolute() else repo_root / args.bounds
    terrain_path = Path(args.terrain) if Path(args.terrain).is_absolute() else repo_root / args.terrain
    output_dir = Path(args.output) if Path(args.output).is_absolute() else repo_root / args.output
    preview_path = None
    if args.preview_out:
        preview_path = Path(args.preview_out) if Path(args.preview_out).is_absolute() else repo_root / args.preview_out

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

    stats = generate_home_valley(
        vars_path,
        bounds_path,
        output_dir,
        seed_override=args.seed,
        preview_out=preview_path,
    )
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
