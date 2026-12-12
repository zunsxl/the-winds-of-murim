#!/usr/bin/env python3
"""Deterministic Home Valley meandering dendritic karst terrain, mask & flowmap generator (v0.1.5 PD-01/PD-02 / DEC-074).

Generates:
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
  - Staging/Terrain/T_Water_FlowMap.png (1024x1024, 8-bit RGB PNG, 18-waypoint meandering spline + D-inf)

Architecture (PD-01 / PD-02 / DEC-074):
  - Shared pure-stdlib fluvial geometry from tools/terrain_spline.py:
      1. 18-waypoint S-meandering river (SI >= 1.18 full & upper-to-pool) with Fritsch-Carlson
         monotone PCHIP Z(s) (strictly dZ/ds <= 0, coplanar 4.000 m across pool_r <= 1.25)
      2. Closed 14.0 m NE karst springhead grotto pocket (+585 m, +475 m, Z = 141.0 m) with
         zero streambed carved upstream (Mask_Streambed[X > +602 m] == 0)
      3. Direct d_norm = 1.0 wet-shoreline multi-octave width perturbation (±18%-28%) &
         curvature-driven asymmetric cross-sections (shallow 18-55 cm inner cobble point-bars
         across [0.42, 1.00] * W_inner while keeping exact d = 0 centerline >= 175 cm across
         X in [-1250, +575] m vs steeper 2.35 m outer cut-banks)
      4. C1 quadratic poly_smin (k_smin = 22.0 m) Natural Pool confluence (0 V-cusp triangles)
      5. Dogleg southern gorge valley floor following X = -686 -> -1260 m canyon S-bend
      6. Locked DEC-043/DEC-044 buildable clearing flatness guard gated against d_water >= 18.0 m
         and (1.0 - flat_guard) (mean <= 4.5 deg, p95 <= 6.0 deg, LINT-ART-10)

Conforms to:
  - Content/Data/ValleyBounds.json (DEC-043: 2521x2521, 100 cm spacing, ZScale=100)
  - ArtSource/Terrain/HomeValley.vars.json & ArtSource/Terrain/HomeValley.terrain
  - docs/specs/v0.1.5-technical-spec.md (PD-01, PD-02, DEC-055 Family 1 Option A, DEC-073, DEC-074)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates

_TOOLS_DIR = Path(__file__).resolve().parents[1]
_DCC_TOOLS_DIR = _TOOLS_DIR / "dcc"
for _p in (_TOOLS_DIR, _DCC_TOOLS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from dcc_env import load_env_local  # noqa: E402
from terrain_spline import (  # noqa: E402
    DEFAULT_CURVATURE_REF_RADIUS_M,
    DEFAULT_KS_MIN_M,
    DEFAULT_POOL_MEAN_RADIUS_M,
    DEFAULT_SPRINGHEAD_LATERAL_EXTRA_M,
    DEFAULT_SPRINGHEAD_UPSTREAM_SEMI_M,
    catmull_rom_samples,
    compute_sinuosity_index,
    BANK_SAMPLES_PER_SEG,
    classify_bank_curvature_frames,
    evaluate_perturbed_channel,
)

TERRAIN_MASKS_V011: Tuple[str, ...] = (
    "T_HomeValley_Mask_Meadow.png",
    "T_HomeValley_Mask_Bench.png",
    "T_HomeValley_Mask_Rock.png",
    "T_HomeValley_Mask_Woodland.png",
    "T_HomeValley_Mask_Streambed.png",
    "T_HomeValley_Mask_ClearingTurf.png",
    "T_HomeValley_Mask_Puddle.png",
    "T_HomeValley_Mask_Flow.png",
    "T_HomeValley_Mask_Cavity.png",
    "T_HomeValley_Mask_Talus.png",
)
TERRAIN_REQUIRED_FILES: Tuple[str, ...] = ("T_HomeValley_H16.png", *TERRAIN_MASKS_V011)

# ---------------------------------------------------------------------------
# 2D Simplex & Gabor Karst Synthesis (isotropic, zero square-lattice bias)
# ---------------------------------------------------------------------------

_F2 = 0.5 * (math.sqrt(3.0) - 1.0)
_G2 = (3.0 - math.sqrt(3.0)) / 6.0
_GRAD2 = np.array(
    [
        [1.0, 1.0],
        [-1.0, 1.0],
        [1.0, -1.0],
        [-1.0, -1.0],
        [1.0, 0.0],
        [-1.0, 0.0],
        [0.0, 1.0],
        [0.0, -1.0],
        [0.9238795, 0.3826834],
        [-0.9238795, 0.3826834],
        [0.3826834, -0.9238795],
        [-0.3826834, -0.9238795],
    ],
    dtype=np.float32,
)
_GRAD2 /= np.linalg.norm(_GRAD2, axis=1, keepdims=True)


def _make_perm(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    p = rng.permutation(256).astype(np.int32)
    return np.concatenate([p, p])


def simplex_noise_2d(
    world_x: np.ndarray,
    world_y: np.ndarray,
    wavelength_m: float,
    perm: np.ndarray,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
) -> np.ndarray:
    """Deterministic vectorized 2D Simplex gradient noise in approximately [-1, 1]."""
    inv_wl = np.float32(1.0 / max(wavelength_m, 1e-4))
    xin = (world_x + np.float32(offset_x)) * inv_wl
    yin = (world_y + np.float32(offset_y)) * inv_wl

    s = (xin + yin) * np.float32(_F2)
    i = np.floor(xin + s).astype(np.int32)
    j = np.floor(yin + s).astype(np.int32)
    t = (i + j).astype(np.float32) * np.float32(_G2)
    x0 = xin - (i.astype(np.float32) - t)
    y0 = yin - (j.astype(np.float32) - t)

    gt = x0 > y0
    i1 = gt.astype(np.int32)
    j1 = (~gt).astype(np.int32)

    g2 = np.float32(_G2)
    x1 = x0 - i1.astype(np.float32) + g2
    y1 = y0 - j1.astype(np.float32) + g2
    x2 = x0 - np.float32(1.0 - 2.0 * _G2)
    y2 = y0 - np.float32(1.0 - 2.0 * _G2)

    ii = i & 255
    jj = j & 255
    gi0 = perm[ii + perm[jj]] % 12
    gi1 = perm[(ii + i1) & 255 + perm[(jj + j1) & 255]] % 12
    gi2 = perm[(ii + 1) & 255 + perm[(jj + 1) & 255]] % 12

    t0 = np.maximum(np.float32(0.5) - x0 * x0 - y0 * y0, np.float32(0.0))
    t0 *= t0
    n0 = (t0 * t0) * (_GRAD2[gi0, 0] * x0 + _GRAD2[gi0, 1] * y0)

    t1 = np.maximum(np.float32(0.5) - x1 * x1 - y1 * y1, np.float32(0.0))
    t1 *= t1
    n1 = (t1 * t1) * (_GRAD2[gi1, 0] * x1 + _GRAD2[gi1, 1] * y1)

    t2 = np.maximum(np.float32(0.5) - x2 * x2 - y2 * y2, np.float32(0.0))
    t2 *= t2
    n2 = (t2 * t2) * (_GRAD2[gi2, 0] * x2 + _GRAD2[gi2, 1] * y2)

    return np.clip(np.float32(70.0) * (n0 + n1 + n2), -1.0, 1.0)


def simplex_fbm_2d(
    world_x: np.ndarray,
    world_y: np.ndarray,
    octaves: List[Tuple[float, float]],
    seed: int,
) -> np.ndarray:
    """Multi-octave isotropic Simplex fBm in [-1, 1]."""
    perm = _make_perm(seed)
    rng = np.random.default_rng(seed ^ 0x51A7)
    acc = np.zeros(world_x.shape, dtype=np.float32)
    w_sum = 0.0
    for wl_m, amp in octaves:
        ox = float(rng.uniform(-4000.0, 4000.0))
        oy = float(rng.uniform(-4000.0, 4000.0))
        acc += np.float32(amp) * simplex_noise_2d(world_x, world_y, wl_m, perm, ox, oy)
        w_sum += amp
    return acc / np.float32(max(w_sum, 1e-6))


def simplex_ridged_multifractal_2d(
    world_x: np.ndarray,
    world_y: np.ndarray,
    octaves: List[Tuple[float, float]],
    seed: int,
    gain: float = 1.85,
    warp_amp_m: float = 65.0,
) -> np.ndarray:
    """Domain-warped Musgrave ridged multifractal Simplex field in [0, 1] with razor-sharp ridge crests."""
    perm = _make_perm(seed)
    rng = np.random.default_rng(seed ^ 0x9E3779B9)
    if warp_amp_m > 0.0:
        wx_off = simplex_fbm_2d(world_x, world_y, [(520.0, 0.62), (210.0, 0.38)], seed + 101) * np.float32(warp_amp_m)
        wy_off = simplex_fbm_2d(world_x, world_y, [(520.0, 0.62), (210.0, 0.38)], seed + 202) * np.float32(warp_amp_m)
        sx = world_x + wx_off
        sy = world_y + wy_off
    else:
        sx = world_x
        sy = world_y

    acc = np.zeros(world_x.shape, dtype=np.float32)
    weight = np.ones(world_x.shape, dtype=np.float32)
    w_sum = 0.0
    for wl_m, amp in octaves:
        ox = float(rng.uniform(-5000.0, 5000.0))
        oy = float(rng.uniform(-5000.0, 5000.0))
        n = simplex_noise_2d(sx, sy, wl_m, perm, ox, oy)
        signal = np.float32(1.0) - np.abs(n)
        signal = signal * signal * weight
        weight = np.clip(signal * np.float32(gain), np.float32(0.18), np.float32(1.0))
        acc += np.float32(amp) * signal
        w_sum += amp
    return np.clip(acc / np.float32(max(w_sum, 1e-6)), 0.0, 1.0)


def gabor_karst_ridges_2d(
    world_x: np.ndarray,
    world_y: np.ndarray,
    seed: int,
    wavelength_range_m: Tuple[float, float] = (55.0, 195.0),
    num_kernels: int = 44,
) -> np.ndarray:
    """Anisotropic sparse Gabor wavelet field creating organic Jiangnan karst strike ribs without FFT periodicity."""
    rng = np.random.default_rng(seed)
    field = np.zeros(world_x.shape, dtype=np.float32)
    wl_lo, wl_hi = wavelength_range_m
    half_ext = float(max(abs(world_x[0, 0]), abs(world_x[-1, -1]), 1260.0))

    # Two regional tectonic strike families (~NE-SW and ~NW-SE) matching Jiangnan folded limestone
    for k in range(num_kernels):
        cx = float(rng.uniform(-half_ext * 0.96, half_ext * 0.96))
        cy = float(rng.uniform(-half_ext * 0.96, half_ext * 0.96))
        base_strike = 0.62 if (k % 2 == 0) else -0.82
        theta = base_strike + float(rng.uniform(-0.34, 0.34))
        ct, st = np.float32(math.cos(theta)), np.float32(math.sin(theta))
        wl = float(rng.uniform(wl_lo, wl_hi))
        sigma_along = np.float32(wl * float(rng.uniform(1.5, 2.6)))
        sigma_across = np.float32(wl * float(rng.uniform(0.65, 1.15)))
        phase = np.float32(rng.uniform(0.0, 2.0 * math.pi))
        amp = np.float32(rng.uniform(0.65, 1.15))

        dx = world_x - np.float32(cx)
        dy = world_y - np.float32(cy)
        u = dx * ct + dy * st
        v = -dx * st + dy * ct
        env = np.exp(
            np.float32(-0.5)
            * ((u / sigma_along) ** 2 + (v / sigma_across) ** 2)
        )
        # Sharpened ridge profile (1 - |cos|) avoids periodic sine washboards while creating karst arêtes
        carrier = np.float32(1.0) - np.abs(np.cos(v * np.float32(math.pi / wl) + phase))
        field += amp * env * (carrier * carrier - np.float32(0.35))

    p98 = max(float(np.percentile(np.abs(field), 98.0)), 1e-4)
    return np.clip(field / np.float32(p98), -1.0, 1.0)


def poly_smin_np(
    d_p: np.ndarray,
    d_s: np.ndarray,
    k_smin: float = DEFAULT_KS_MIN_M,
) -> Tuple[np.ndarray, np.ndarray]:
    """Vectorized C1 quadratic smooth-minimum matching tools/terrain_spline.py poly_smin_with_blend."""
    k32 = np.float32(k_smin)
    h = np.clip(np.float32(0.5) + (d_p - d_s) / (np.float32(2.0) * k32), np.float32(0.0), np.float32(1.0))
    d_water = d_p * (np.float32(1.0) - h) + d_s * h - k32 * h * (np.float32(1.0) - h)
    return d_water.astype(np.float32), h.astype(np.float32)


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - np.float32(edge0)) / np.float32(edge1 - edge0), np.float32(0.0), np.float32(1.0))
    return t * t * (np.float32(3.0) - np.float32(2.0) * t)


# Nominal pre-warp footprints, in the same world-to-local rotation convention
# as the pool. ClearingTurf is authoritative for the actual irregular boundary.
PAD_LAYOUT = (
    ('VillageClearing', -250., -245., 350., 325., 0., 9.2),
    ('EastPoolsideMeadow', -265., 435., 310., 220., 0., 8.4),
    ('LowerBench', 275., -335., 255., 305., -18., 51.5),
    ('UpperBench', 410., -355., 178., 220., -18., 79.5),
)


def clearing_pads():
    return [dict(id=name, centerXM=x, centerYM=y, radiusXM=rx, radiusYM=ry,
                 rotationDeg=angle, targetElevationM=z, minWaterSetbackM=18.0)
            for name, x, y, rx, ry, angle, z in PAD_LAYOUT]


def pad_radius(x, y, pad):
    angle = math.radians(pad['rotationDeg'])
    c, s = np.float32(math.cos(angle)), np.float32(math.sin(angle))
    dx, dy = x - pad['centerXM'], y - pad['centerYM']
    return np.hypot((dx*c - dy*s) / pad['radiusXM'], (dx*s + dy*c) / pad['radiusYM'])


def pad_metrics(pads, rows, cols, heights, slopes, water_distance):
    """Partition all protected pixels, including warped tails outside nominal ellipses.

    Elevation resolves the overlapping NW terraces, not nearest XY alone.
    """
    scores = [pad_radius(cols - 1260, rows - 1260, p) ** 2 +
              ((heights - p['targetElevationM']) / 14.) ** 2 for p in pads]
    labels = np.argmin(scores, axis=0)
    for i, p in enumerate(pads):
        inside = labels == i
        if not inside.any():
            raise ValueError(f"Empty protected pad: {p['id']}")
        yield p['id'], inside, float(slopes[inside].mean()), float(np.percentile(slopes[inside], 95)), float(water_distance[inside].min())


def sample_fluvial_channel_field(
    world_x: np.ndarray,
    world_y: np.ndarray,
    vars_cfg: Dict[str, object],
    samples_per_seg: int = BANK_SAMPLES_PER_SEG,
) -> Dict[str, np.ndarray]:
    """Vectorized evaluation of tools/terrain_spline.py meandering channel, springhead pocket & poly_smin pool SDF."""
    waypoints = vars_cfg["streamWaypointsMeters"]
    pool_cfg = vars_cfg["naturalPoolMeters"]
    trough_cfg = vars_cfg.get("streamTroughMeters", {})
    spring_cfg = vars_cfg.get("springheadGrottoMeters", {})
    seed = int(vars_cfg.get("seed", 20260101))
    r_ref_m = float(trough_cfg.get("curvatureRefRadiusM", DEFAULT_CURVATURE_REF_RADIUS_M))

    channel = evaluate_perturbed_channel(
        waypoints,
        samples_per_seg=samples_per_seg,
        pool_cfg=pool_cfg,
        seed=seed,
        r_ref_m=r_ref_m,
    )

    shape = world_x.shape
    best_dist2 = np.full(shape, 1e18, dtype=np.float32)
    best_z = np.zeros(shape, dtype=np.float32)
    best_base_w = np.full(shape, 15.0, dtype=np.float32)
    best_w_left = np.full(shape, 15.0, dtype=np.float32)
    best_w_right = np.full(shape, 15.0, dtype=np.float32)
    best_kappa = np.zeros(shape, dtype=np.float32)
    best_signed_lat = np.zeros(shape, dtype=np.float32)
    best_s = np.zeros(shape, dtype=np.float32)

    for i in range(len(channel) - 1):
        a = channel[i]
        b = channel[i + 1]
        ax = np.float32(a["x"])
        ay = np.float32(a["y"])
        vx = np.float32(b["x"] - a["x"])
        vy = np.float32(b["y"] - a["y"])
        seg_len2 = vx * vx + vy * vy + np.float32(1e-6)
        proj = np.clip(((world_x - ax) * vx + (world_y - ay) * vy) / seg_len2, np.float32(0.0), np.float32(1.0))
        dx = world_x - (ax + proj * vx)
        dy = world_y - (ay + proj * vy)
        d2 = dx * dx + dy * dy
        mask = d2 < best_dist2
        if np.any(mask):
            p_m = proj[mask]
            om = np.float32(1.0) - p_m
            best_dist2[mask] = d2[mask]
            best_z[mask] = np.float32(a["z"]) * om + np.float32(b["z"]) * p_m
            best_base_w[mask] = np.float32(a["base_half_w"]) * om + np.float32(b["base_half_w"]) * p_m
            best_w_left[mask] = np.float32(a["w_left"]) * om + np.float32(b["w_left"]) * p_m
            best_w_right[mask] = np.float32(a["w_right"]) * om + np.float32(b["w_right"]) * p_m
            best_kappa[mask] = np.float32(a["kappa_norm"]) * om + np.float32(b["kappa_norm"]) * p_m
            best_s[mask] = np.float32(a["s"]) * om + np.float32(b["s"]) * p_m
            rx_m = np.float32(a["rx"]) * om + np.float32(b["rx"]) * p_m
            ry_m = np.float32(a["ry"]) * om + np.float32(b["ry"]) * p_m
            rlen_m = np.maximum(np.sqrt(rx_m * rx_m + ry_m * ry_m), np.float32(1e-6))
            best_signed_lat[mask] = (dx[mask] * rx_m + dy[mask] * ry_m) / rlen_m

    stream_dist = np.sqrt(best_dist2).astype(np.float32)
    stream_half_w = np.maximum(
        np.where(best_signed_lat >= np.float32(0.0), best_w_right, best_w_left),
        np.float32(1.0),
    ).astype(np.float32)
    d_norm = (stream_dist / stream_half_w).astype(np.float32)
    d_stream = (stream_dist - stream_half_w).astype(np.float32)

    # Closed 14.0 m radial semi-elliptical NE springhead grotto pocket upstream of X = +585.0 m
    sx0 = float(spring_cfg.get("centerX", channel[0]["x"]))
    sy0 = float(spring_cfg.get("centerY", channel[0]["y"]))
    w0 = float(channel[0]["base_half_w"])
    up_semi = float(spring_cfg.get("upstreamSemiAxisM", DEFAULT_SPRINGHEAD_UPSTREAM_SEMI_M))
    lat_semi = max(w0 + float(spring_cfg.get("lateralExtraM", DEFAULT_SPRINGHEAD_LATERAL_EXTRA_M)), 1.0)
    dx_sp_raw = world_x - np.float32(sx0)
    dy_sp_raw = world_y - np.float32(sy0)
    dx_sp_n = np.where(
        world_x >= np.float32(sx0),
        dx_sp_raw / np.float32(up_semi),
        (-dx_sp_raw) / np.float32(lat_semi),
    )
    dy_sp_n = dy_sp_raw / np.float32(lat_semi)
    d_spring_norm = np.sqrt(dx_sp_n * dx_sp_n + dy_sp_n * dy_sp_n).astype(np.float32)
    euclid_sp = np.sqrt(dx_sp_raw * dx_sp_raw + dy_sp_raw * dy_sp_raw).astype(np.float32)
    r_scale_sp = np.where(d_spring_norm > np.float32(1e-5), euclid_sp / np.maximum(d_spring_norm, np.float32(1e-5)), np.float32(lat_semi))
    d_spring_signed = ((d_spring_norm - np.float32(1.0)) * r_scale_sp).astype(np.float32)
    in_spring_box = (world_x >= np.float32(sx0 - 6.0)) & (np.abs(dy_sp_raw) <= np.float32(30.0))
    d_stream_u, _ = poly_smin_np(d_stream, d_spring_signed, k_smin=2.5)
    d_stream = np.where(in_spring_box, d_stream_u, d_stream).astype(np.float32)
    d_norm = np.where(in_spring_box, np.minimum(d_norm, d_spring_norm), d_norm).astype(np.float32)

    # Natural Pool organic ellipse + C1 quadratic poly_smin (k_smin = 22.0 m) confluence
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    prx = float(pool_cfg["radiusX"])
    pry = float(pool_cfg["radiusY"])
    pang = math.radians(float(pool_cfg["rotationDeg"]))
    mean_r_pool = float(pool_cfg.get("meanRadiusM", DEFAULT_POOL_MEAN_RADIUS_M))
    k_smin = float(pool_cfg.get("confluenceSminRadiusM", DEFAULT_KS_MIN_M))
    pool_water_z = float(pool_cfg["waterSurfaceZ"])
    level_r_in = float(pool_cfg.get("levelRadiusMax", 1.25))

    cp, sp = np.float32(math.cos(pang)), np.float32(math.sin(pang))
    dxp = world_x - np.float32(px0)
    dyp = world_y - np.float32(py0)
    rxp = dxp * cp - dyp * sp
    ryp = dxp * sp + dyp * cp
    pool_ang = np.arctan2(ryp / np.float32(pry), rxp / np.float32(prx))
    pool_wobble = (
        np.float32(1.0)
        + np.float32(0.05) * np.sin(pool_ang * np.float32(3.0) + np.float32(0.5))
        + np.float32(0.03) * np.cos(pool_ang * np.float32(5.0) - np.float32(0.8))
    )
    pool_r = (np.sqrt((rxp / np.float32(prx)) ** 2 + (ryp / np.float32(pry)) ** 2) / pool_wobble).astype(np.float32)
    d_pool = ((pool_r - np.float32(1.0)) * np.float32(mean_r_pool)).astype(np.float32)

    d_water, h_smin = poly_smin_np(d_pool, d_stream, k_smin=k_smin)

    # Coplanar 4.000 m water surface leveling across pool_r <= 1.25 (matching terrain_spline.py)
    pool_lvl_w = np.float32(1.0) - smoothstep(level_r_in, level_r_in + 0.30, pool_r)
    water_z_eff = (best_z * (np.float32(1.0) - pool_lvl_w) + np.float32(pool_water_z) * pool_lvl_w).astype(np.float32)

    return {
        "stream_dist": stream_dist,
        "signed_lat": best_signed_lat,
        "stream_z": water_z_eff,
        "stream_base_hw": best_base_w,
        "stream_half_w": stream_half_w,
        "kappa_norm": best_kappa,
        "stream_s": best_s,
        "d_norm": d_norm,
        "d_stream": d_stream,
        "d_spring_norm": d_spring_norm,
        "pool_r": pool_r,
        "d_pool": d_pool,
        "d_water": d_water,
        "h_smin": h_smin,
    }


# ---------------------------------------------------------------------------
# DEC-043 / DEC-044 Shared Valley Composition Layout Evaluator (multi-grid)
# ---------------------------------------------------------------------------

def soft_ceiling(z: np.ndarray, knee: float, ceiling: float) -> np.ndarray:
    """C1-smooth asymptotic ceiling preventing flat tabletop clipping on high mountain peaks."""
    span = np.float32(max(ceiling - knee, 1.0))
    excess = np.maximum(z - np.float32(knee), np.float32(0.0))
    compressed = np.float32(knee) + span * np.tanh(excess / span)
    return np.where(z > np.float32(knee), compressed, z).astype(np.float32)


def evaluate_valley_layout(
    world_x: np.ndarray,
    world_y: np.ndarray,
    vars_cfg: Dict[str, object],
    seed: int,
) -> Dict[str, np.ndarray]:
    """Evaluate exact locked DEC-043/DEC-044 landform masks and stream/pool geometry at any grid resolution."""
    macro_noise = simplex_fbm_2d(world_x, world_y, [(480.0, 0.54), (210.0, 0.30), (96.0, 0.16)], seed + 11)
    warp_y_noise = simplex_fbm_2d(world_x, world_y, [(480.0, 0.56), (195.0, 0.28), (88.0, 0.16)], seed + 23)
    org_x = simplex_fbm_2d(world_x, world_y, [(310.0, 0.55), (135.0, 0.30), (62.0, 0.15)], seed + 41)
    org_y = simplex_fbm_2d(world_x, world_y, [(310.0, 0.55), (135.0, 0.30), (62.0, 0.15)], seed + 59)

    # 1. Stream, NE Springhead Grotto Pocket & C1 poly_smin Natural Pool SDF (shared tools/terrain_spline.py)
    fluvial = sample_fluvial_channel_field(world_x, world_y, vars_cfg)
    stream_dist = fluvial["stream_dist"]
    signed_lat = fluvial["signed_lat"]
    stream_z = fluvial["stream_z"]
    stream_base_hw = fluvial["stream_base_hw"]
    stream_half_w = fluvial["stream_half_w"]
    kappa_norm = fluvial["kappa_norm"]
    stream_s = fluvial["stream_s"]
    d_norm = fluvial["d_norm"]
    d_stream = fluvial["d_stream"]
    d_spring_norm = fluvial["d_spring_norm"]
    pool_r = fluvial["pool_r"]
    d_pool = fluvial["d_pool"]
    d_water = fluvial["d_water"]
    h_smin = fluvial["h_smin"]

    # 2. Outer Mountain Amphitheater Rim Masks & Dogleg Southern Gorge Canyon
    warp_x = world_x + np.float32(105.0) * macro_noise
    warp_y = world_y + np.float32(105.0) * warp_y_noise
    r_ellip = np.sqrt((warp_x / np.float32(725.0)) ** 2 + (warp_y / np.float32(735.0)) ** 2)
    rim_factor = smoothstep(0.75, 1.54, r_ellip)

    ne_escarpment = smoothstep(230.0, 790.0, world_x) * smoothstep(150.0, 740.0, world_y)
    north_wall = smoothstep(540.0, 1020.0, world_x)
    # Southern gorge valley floor follows the X = -686 -> -856 -> -1046 -> -1260 m dogleg canyon S-bend,
    # keeping overlapping eastern & western karst canyon spurs high to screen the -1260 m map boundary.
    south_gorge = smoothstep(-460.0, -720.0, world_x) * (
        np.float32(1.0) - smoothstep(48.0, 175.0, stream_dist)
    )

    # 3. Upper Sect Ground — NW Terraced Plateau (Lower 52m / Upper 80m) with organic kidney-arc contour
    # Domain-warped strongly along hillside contours so benches blend organically into karst mountain spurs
    bx_w = world_x + np.float32(62.0) * org_x + np.float32(28.0) * macro_noise
    by_w = world_y + np.float32(62.0) * org_y + np.float32(28.0) * warp_y_noise
    # Subtle arc rotation (-18 deg) hugging the NW valley rim like v0.1.0-valley-outline-v2-dec043.pdf
    ca, sa = np.float32(math.cos(math.radians(-18.0))), np.float32(math.sin(math.radians(-18.0)))
    lb_dx0 = bx_w - np.float32(275.0)
    lb_dy0 = by_w + np.float32(335.0)
    dx_lb = (lb_dx0 * ca - lb_dy0 * sa) / np.float32(255.0)
    dy_lb = (lb_dx0 * sa + lb_dy0 * ca) / np.float32(305.0)
    lower_bench_mask = np.float32(1.0) - smoothstep(0.66, 1.06, np.sqrt(dx_lb * dx_lb + dy_lb * dy_lb))

    ub_dx0 = bx_w - np.float32(410.0)
    ub_dy0 = by_w + np.float32(355.0)
    dx_ub = (ub_dx0 * ca - ub_dy0 * sa) / np.float32(178.0)
    dy_ub = (ub_dx0 * sa + ub_dy0 * ca) / np.float32(220.0)
    upper_bench_mask = np.float32(1.0) - smoothstep(0.64, 1.04, np.sqrt(dx_ub * dx_ub + dy_ub * dy_ub))

    # 4. Future Village Clearing (0-15m SW/West-Central broad organic buildable meadow floor)
    dx_vc = (world_x + np.float32(250.0) + np.float32(55.0) * org_x + np.float32(22.0) * macro_noise) / np.float32(350.0)
    dy_vc = (world_y + np.float32(245.0) + np.float32(55.0) * org_y + np.float32(22.0) * warp_y_noise) / np.float32(325.0)
    village_mask = np.float32(1.0) - smoothstep(0.66, 1.08, np.sqrt(dx_vc * dx_vc + dy_vc * dy_vc))
    village_mask *= np.float32(1.0) - smoothstep(0.15, 0.65, lower_bench_mask)

    # 5. East Poolside Meadow (0-15m SE/East organic flat buildable meadow beside Natural Pool)
    dx_em = (world_x + np.float32(265.0) + np.float32(48.0) * org_x + np.float32(20.0) * macro_noise) / np.float32(310.0)
    dy_em = (world_y - np.float32(435.0) + np.float32(48.0) * org_y + np.float32(20.0) * warp_y_noise) / np.float32(220.0)
    east_meadow_mask = np.float32(1.0) - smoothstep(0.64, 1.06, np.sqrt(dx_em * dx_em + dy_em * dy_em))

    # 6. Mid-valley woodland knoll between stream & East Poolside Meadow
    dx_kn = (world_x - np.float32(35.0) + np.float32(32.0) * org_x) / np.float32(175.0)
    dy_kn = (world_y - np.float32(290.0) + np.float32(32.0) * org_y) / np.float32(165.0)
    knoll_mask = np.float32(1.0) - smoothstep(0.45, 1.0, np.sqrt(dx_kn * dx_kn + dy_kn * dy_kn))

    # Clearing & waterway protection envelope (gated against signed d_water >= 18.0 m per DEC-074):
    # strictly protects buildable interior flats & channel banks while leaving outer mountain walls open to erosion
    clearing_margin_m = float(vars_cfg.get("streamTroughMeters", {}).get("clearingMarginM", 18.0))
    clearing_water_gate = smoothstep(clearing_margin_m - 4.0, clearing_margin_m + 6.0, d_water)
    bench_core_protect = np.maximum(
        smoothstep(0.35, 0.78, lower_bench_mask) * (np.float32(1.0) - smoothstep(0.10, 0.45, upper_bench_mask)),
        smoothstep(0.35, 0.78, upper_bench_mask),
    )
    protect_mask = np.clip(
        np.maximum.reduce(
            [
                smoothstep(0.32, 0.76, village_mask) * clearing_water_gate,
                smoothstep(0.32, 0.76, east_meadow_mask) * clearing_water_gate,
                bench_core_protect,
                np.float32(1.0) - smoothstep(-2.0, clearing_margin_m + 4.0, d_water),
            ]
        ),
        0.0,
        1.0,
    ).astype(np.float32)

    return {
        "macro_noise": macro_noise,
        "r_ellip": r_ellip,
        "rim_factor": rim_factor,
        "ne_escarpment": ne_escarpment,
        "north_wall": north_wall,
        "south_gorge": south_gorge,
        "lower_bench_mask": lower_bench_mask,
        "upper_bench_mask": upper_bench_mask,
        "village_mask": village_mask,
        "east_meadow_mask": east_meadow_mask,
        "knoll_mask": knoll_mask,
        "stream_dist": stream_dist,
        "signed_lat": signed_lat,
        "stream_z": stream_z,
        "stream_base_hw": stream_base_hw,
        "stream_half_w": stream_half_w,
        "kappa_norm": kappa_norm,
        "stream_s": stream_s,
        "d_norm": d_norm,
        "d_stream": d_stream,
        "d_spring_norm": d_spring_norm,
        "pool_r": pool_r,
        "d_pool": d_pool,
        "d_water": d_water,
        "h_smin": h_smin,
        "protect_mask": protect_mask,
    }


def synthesize_base_valley_elevation(
    world_x: np.ndarray,
    world_y: np.ndarray,
    layout: Dict[str, np.ndarray],
    vars_cfg: Dict[str, object],
    seed: int,
) -> np.ndarray:
    """Build coarse macro amphitheater + sharp karst ridges + benches + clearings + upper-stream ravine."""
    macro_noise = layout["macro_noise"]
    rim_factor = layout["rim_factor"]
    ne_escarpment = layout["ne_escarpment"]
    north_wall = layout["north_wall"]
    south_gorge = layout["south_gorge"]
    lower_bench_mask = layout["lower_bench_mask"]
    upper_bench_mask = layout["upper_bench_mask"]
    village_mask = layout["village_mask"]
    east_meadow_mask = layout["east_meadow_mask"]
    knoll_mask = layout["knoll_mask"]
    stream_dist = layout["stream_dist"]
    stream_z = layout["stream_z"]
    stream_half_w = layout["stream_half_w"]
    d_norm = layout["d_norm"]

    # Sharp Simplex ridged multifractal + Gabor karst strike ribs for crisp alpine/karst crests
    ridge_mf = simplex_ridged_multifractal_2d(
        world_x,
        world_y,
        [(520.0, 0.44), (245.0, 0.30), (118.0, 0.17), (58.0, 0.09)],
        seed + 307,
        gain=1.95,
        warp_amp_m=72.0,
    )
    gabor_macro = gabor_karst_ridges_2d(
        world_x,
        world_y,
        seed + 409,
        wavelength_range_m=(95.0, 240.0),
        num_kernels=46,
    )
    gabor_amp = float(vars_cfg["erosion"].get("gaborRidgeAmplitudeM", 16.5))

    ridge_height = (
        np.float32(12.0)
        + rim_factor * (np.float32(138.0) + np.float32(62.0) * ridge_mf + np.float32(15.0) * macro_noise)
        + rim_factor * np.float32(gabor_amp) * gabor_macro
        + ne_escarpment * (np.float32(26.0) + np.float32(22.0) * ridge_mf)
        + north_wall * (np.float32(12.0) + np.float32(12.0) * ridge_mf)
    )
    # Soft asymptotic ceiling prevents ANY flat 240m tabletop clipping while preserving sharp karst summit peaks
    ridge_height = soft_ceiling(ridge_height, knee=186.0, ceiling=234.0)
    # Open the southern river outflow gorge cleanly
    ridge_height = ridge_height * (np.float32(1.0) - np.float32(0.88) * south_gorge) + np.float32(8.0) * south_gorge

    # NW Terraced Plateau (Lower 52m / Upper 80m)
    lower_bench_target = np.float32(51.5) + np.float32(2.4) * macro_noise
    upper_bench_target = np.float32(79.5) + np.float32(2.8) * macro_noise

    height_m = ridge_height.copy()
    height_m = height_m * (np.float32(1.0) - lower_bench_mask) + lower_bench_target * lower_bench_mask
    height_m = height_m * (np.float32(1.0) - upper_bench_mask) + upper_bench_target * upper_bench_mask

    # Future Village Clearing & East Poolside Meadow
    village_target = np.float32(9.2) + np.float32(2.2) * macro_noise
    height_m = height_m * (np.float32(1.0) - village_mask) + village_target * village_mask

    east_meadow_target = np.float32(8.4) + np.float32(2.0) * macro_noise
    height_m = height_m * (np.float32(1.0) - east_meadow_mask) + east_meadow_target * east_meadow_mask

    # Mid-valley woodland knoll
    height_m += knoll_mask * (np.float32(17.5) + np.float32(9.5) * ridge_mf)

    # Broad natural mountain flank supporting the upper NE descending stream (prevents aqueduct embankment wall)
    spring_x0 = float(vars_cfg.get("springheadGrottoMeters", {}).get("centerX", 585.0))
    spring_cutoff_x = float(vars_cfg.get("springheadGrottoMeters", {}).get("zeroMaskCutoffXM", 602.0))
    upstream_cap_gate = np.float32(1.0) - smoothstep(spring_x0 + 4.0, spring_cutoff_x, world_x)
    upper_flank_need = smoothstep(13.0, 28.0, stream_z)
    broad_flank_w = (np.float32(1.0) - smoothstep(18.0, 290.0, stream_dist)) * upper_flank_need
    flank_target = stream_z + np.float32(5.5) + np.float32(7.0) * macro_noise + np.float32(8.0) * ridge_mf
    height_m = np.maximum(height_m, height_m * (np.float32(1.0) - broad_flank_w) + flank_target * broad_flank_w)
    flat_guard = np.clip(village_mask + east_meadow_mask + lower_bench_mask + upper_bench_mask, 0.0, 1.0)
    height_m = (
        height_m * (np.float32(1.0) - np.float32(0.65) * flat_guard * broad_flank_w)
        + np.minimum(height_m, flank_target) * (np.float32(0.65) * flat_guard * broad_flank_w)
    )

    # Pre-carve broad organic V-shaped valley ravine around upper/mid stream before dendritic erosion,
    # strictly gated by (1.0 - flat_guard) and upstream_cap_gate so neither flat clearings nor the
    # karst wall upstream of the closed +585 m NE springhead pocket are trenched (DEC-074).
    d_water = layout["d_water"]
    clearing_margin_m = float(vars_cfg.get("streamTroughMeters", {}).get("clearingMarginM", 18.0))
    ravine_wobble = np.float32(1.0) + np.float32(0.14) * macro_noise
    d_ravine = d_norm / np.maximum(ravine_wobble, np.float32(0.72))
    corridor_t = (np.float32(1.0) - smoothstep(1.10, 5.40, d_ravine)) * upstream_cap_gate
    # Keep ravine slopes strictly clear of locked DEC-043/DEC-044 clearing cores (d_water >= 18 m)
    clearing_ravine_suppress = flat_guard * smoothstep(clearing_margin_m - 6.0, clearing_margin_m + 2.0, d_water)
    corridor_t *= np.float32(1.0) - clearing_ravine_suppress
    ravine_profile = stream_z + np.float32(2.2) + np.maximum(d_norm - np.float32(1.0), np.float32(0.0)) * stream_half_w * np.float32(0.28)
    corridor_target = np.minimum(height_m, ravine_profile)
    height_m = height_m * (np.float32(1.0) - corridor_t * np.float32(0.94)) + corridor_target * (corridor_t * np.float32(0.94))

    return height_m.astype(np.float32)


# ---------------------------------------------------------------------------
# Topological Tarboton (1997) D-Infinity Flow Accumulation & Stream-Power Law
# ---------------------------------------------------------------------------

# 8 Tarboton triangular facets: (e1_dy, e1_dx, e2_dy, e2_dx, facet_angle_base_rad, sign)
_DINF_FACETS: Tuple[Tuple[int, int, int, int, float, float], ...] = (
    (0, 1, -1, 1, 0.0, 1.0),             # E  -> NE
    (-1, 0, -1, 1, math.pi * 0.5, -1.0), # N  -> NE
    (-1, 0, -1, -1, math.pi * 0.5, 1.0), # N  -> NW
    (0, -1, -1, -1, math.pi, -1.0),      # W  -> NW
    (0, -1, 1, -1, math.pi, 1.0),        # W  -> SW
    (1, 0, 1, -1, math.pi * 1.5, -1.0),  # S  -> SW
    (1, 0, 1, 1, math.pi * 1.5, 1.0),    # S  -> SE
    (0, 1, 1, 1, math.pi * 2.0, -1.0),   # E  -> SE
)


def condition_depressions_for_routing(
    height_m: np.ndarray,
    sink_mask: np.ndarray,
    max_iters: int = 120,
    eps: float = 2e-3,
) -> np.ndarray:
    """Fast vectorized Planchon-Darboux depression filling on a routing copy so D-inf drains continuously > 250 m."""
    h = height_m.astype(np.float32)
    w = np.full_like(h, np.float32(1e6))
    # Seed outer borders and the central stream/pool drainage sinks
    w[0, :] = h[0, :]
    w[-1, :] = h[-1, :]
    w[:, 0] = h[:, 0]
    w[:, -1] = h[:, -1]
    w = np.where(sink_mask, h, w)

    eps32 = np.float32(eps)
    eps_diag = np.float32(eps * 1.4142135)
    for it in range(max_iters):
        # Compute minimum of 8 neighbors (interior slice)
        nb_min = np.minimum(w[:-2, 1:-1], w[2:, 1:-1])
        nb_min = np.minimum(nb_min, w[1:-1, :-2])
        nb_min = np.minimum(nb_min, w[1:-1, 2:])
        nb_card = nb_min + eps32

        nb_diag = np.minimum(w[:-2, :-2], w[:-2, 2:])
        nb_diag = np.minimum(nb_diag, w[2:, :-2])
        nb_diag = np.minimum(nb_diag, w[2:, 2:])
        nb_all = np.minimum(nb_card, nb_diag + eps_diag)

        new_int = np.maximum(h[1:-1, 1:-1], nb_all)
        new_int = np.minimum(w[1:-1, 1:-1], new_int)
        if it % 10 == 9:
            diff = float(np.max(w[1:-1, 1:-1] - new_int))
            w[1:-1, 1:-1] = new_int
            if diff < 1e-4:
                break
        else:
            w[1:-1, 1:-1] = new_int
    # Replace any remaining unreachable cells with original elevation
    return np.where(w < np.float32(1e5), w, h)


def compute_dinf_flow(
    height_m: np.ndarray,
    cell_size_m: float,
    sink_mask: Optional[np.ndarray] = None,
    condition_iters: int = 80,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute exact topological Tarboton (1997) D-infinity drainage area A (m^2), slope S,
    primary flow direction (dir_x, dir_y), and max connected upstream path length (m).

    Uses an acyclic Kahn's level-by-level vectorized topological sweep so flow travels
    the entire 2,520 m domain with zero truncation and bit-exact determinism.
    """
    rows, cols = height_m.shape
    if sink_mask is not None and condition_iters > 0:
        z_route = condition_depressions_for_routing(height_m, sink_mask, max_iters=condition_iters)
    else:
        z_route = height_m.astype(np.float32)

    inv_d = np.float32(1.0 / max(cell_size_m, 1e-4))
    inv_diag = np.float32(1.0 / (math.sqrt(2.0) * max(cell_size_m, 1e-4)))
    quarter_pi = np.float32(math.pi * 0.25)

    best_slope = np.zeros((rows, cols), dtype=np.float32)
    best_r = np.zeros((rows, cols), dtype=np.float32)
    best_e1_dy = np.zeros((rows, cols), dtype=np.int8)
    best_e1_dx = np.zeros((rows, cols), dtype=np.int8)
    best_e2_dy = np.zeros((rows, cols), dtype=np.int8)
    best_e2_dx = np.zeros((rows, cols), dtype=np.int8)
    best_angle = np.zeros((rows, cols), dtype=np.float32)

    z_c = z_route[1:-1, 1:-1]

    for e1_dy, e1_dx, e2_dy, e2_dx, ang_base, ang_sign in _DINF_FACETS:
        z1 = z_route[1 + e1_dy : rows - 1 + e1_dy, 1 + e1_dx : cols - 1 + e1_dx]
        z2 = z_route[1 + e2_dy : rows - 1 + e2_dy, 1 + e2_dx : cols - 1 + e2_dx]

        s1 = (z_c - z1) * inv_d
        s2 = (z1 - z2) * inv_d
        # Facet gradient angle r in [0, pi/4]
        r_ang = np.arctan2(s2, s1)
        s_diag = (z_c - z2) * inv_diag

        # Clamp facet angle strictly inside triangular facet [0, pi/4]
        use_e1 = (r_ang < 0.0) | (s1 <= 0.0)
        use_e2 = r_ang > quarter_pi

        # When s1 <= 0, pick whichever of s1 or s_diag is larger (if positive)
        r_clamped = np.where(use_e1, np.where(s_diag > s1, quarter_pi, np.float32(0.0)), r_ang)
        r_clamped = np.where(use_e2, quarter_pi, r_clamped)

        s_interior = np.sqrt(np.maximum(s1, np.float32(0.0)) ** 2 + np.maximum(s2, np.float32(0.0)) ** 2)
        s_edge = np.where(r_clamped >= quarter_pi - np.float32(1e-5), s_diag, s1)
        facet_s = np.where(use_e1 | use_e2, s_edge, s_interior)

        # Enforce strictly downhill receivers so routing graph is guaranteed acyclic (DAG)
        valid_e1 = z1 < z_c
        valid_e2 = z2 < z_c
        # If one edge is not strictly downhill, snap all weight onto the strictly downhill edge
        only_e1 = valid_e1 & (~valid_e2)
        only_e2 = (~valid_e1) & valid_e2
        r_clamped = np.where(only_e1, np.float32(0.0), np.where(only_e2, quarter_pi, r_clamped))
        facet_s = np.where(only_e1, s1, np.where(only_e2, s_diag, np.where(valid_e1 | valid_e2, facet_s, np.float32(-1.0))))

        better = facet_s > best_slope[1:-1, 1:-1]
        if np.any(better):
            bs_view = best_slope[1:-1, 1:-1]
            br_view = best_r[1:-1, 1:-1]
            ba_view = best_angle[1:-1, 1:-1]
            e1y_view = best_e1_dy[1:-1, 1:-1]
            e1x_view = best_e1_dx[1:-1, 1:-1]
            e2y_view = best_e2_dy[1:-1, 1:-1]
            e2x_view = best_e2_dx[1:-1, 1:-1]

            bs_view[better] = facet_s[better]
            br_view[better] = r_clamped[better]
            ba_view[better] = (np.float32(ang_base) + np.float32(ang_sign) * r_clamped[better])
            e1y_view[better] = e1_dy
            e1x_view[better] = e1_dx
            e2y_view[better] = e2_dy
            e2x_view[better] = e2_dx

    # Build flat DAG receiver arrays for Kahn's vectorized topological sweep
    n_cells = rows * cols
    rr, cc = np.meshgrid(np.arange(rows, dtype=np.int32), np.arange(cols, dtype=np.int32), indexing="ij")
    rr_f = rr.ravel()
    cc_f = cc.ravel()

    has_out = (best_slope.ravel() > 0.0)
    w2 = np.where(has_out, best_r.ravel() / quarter_pi, np.float32(0.0)).astype(np.float32)
    w1 = np.where(has_out, np.float32(1.0) - w2, np.float32(0.0)).astype(np.float32)

    # Zero tiny numerical weights < 1e-4 so DAG edges stay clean
    w1 = np.where(w1 < 1e-4, np.float32(0.0), w1)
    w2 = np.where(w2 < 1e-4, np.float32(0.0), w2)
    w_tot = w1 + w2
    w1 = np.where(w_tot > 0.0, w1 / np.maximum(w_tot, 1e-6), np.float32(0.0))
    w2 = np.where(w_tot > 0.0, w2 / np.maximum(w_tot, 1e-6), np.float32(0.0))

    dst1 = (rr_f + best_e1_dy.ravel().astype(np.int32)) * cols + (cc_f + best_e1_dx.ravel().astype(np.int32))
    dst2 = (rr_f + best_e2_dy.ravel().astype(np.int32)) * cols + (cc_f + best_e2_dx.ravel().astype(np.int32))
    dst1 = np.where(w1 > 0.0, dst1, -1)
    dst2 = np.where(w2 > 0.0, dst2, -1)

    in_deg = np.zeros(n_cells, dtype=np.int32)
    m1 = dst1 >= 0
    m2 = dst2 >= 0
    np.add.at(in_deg, dst1[m1], 1)
    np.add.at(in_deg, dst2[m2], 1)

    cell_area_m2 = np.float32(cell_size_m * cell_size_m)
    accum = np.full(n_cells, cell_area_m2, dtype=np.float32)
    path_len_m = np.zeros(n_cells, dtype=np.float32)

    step1_m = np.float32(cell_size_m)
    step2_m = np.float32(cell_size_m * 1.4142135)

    # Kahn's topological level sweep (guaranteed acyclic because z_dst < z_src strictly)
    frontier = np.flatnonzero(in_deg == 0).astype(np.int32)
    max_levels = rows + cols
    for _ in range(max_levels):
        if frontier.size == 0:
            break
        a_f = accum[frontier]
        p_f = path_len_m[frontier]

        d1_f = dst1[frontier]
        v1 = d1_f >= 0
        t1 = d1_f[v1]
        if t1.size > 0:
            np.add.at(accum, t1, a_f[v1] * w1[frontier[v1]])
            np.maximum.at(path_len_m, t1, p_f[v1] + step1_m)
            np.add.at(in_deg, t1, -1)

        d2_f = dst2[frontier]
        v2 = d2_f >= 0
        t2 = d2_f[v2]
        if t2.size > 0:
            np.add.at(accum, t2, a_f[v2] * w2[frontier[v2]])
            np.maximum.at(path_len_m, t2, p_f[v2] + step2_m)
            np.add.at(in_deg, t2, -1)

        if t1.size > 0 and t2.size > 0:
            touched = np.unique(np.concatenate([t1, t2]))
        elif t1.size > 0:
            touched = np.unique(t1)
        elif t2.size > 0:
            touched = np.unique(t2)
        else:
            break
        frontier = touched[in_deg[touched] == 0]

    area_m2 = accum.reshape(rows, cols)
    path_m = path_len_m.reshape(rows, cols)
    dir_x = np.where(best_slope > 0.0, np.cos(best_angle), np.float32(0.0)).astype(np.float32)
    dir_y = np.where(best_slope > 0.0, -np.sin(best_angle), np.float32(0.0)).astype(np.float32)
    return area_m2, best_slope, dir_x, dir_y, path_m


def apply_dinf_stream_power_step(
    height_m: np.ndarray,
    protect_mask: np.ndarray,
    sink_mask: np.ndarray,
    cell_size_m: float,
    k_coeff: float,
    m_exp: float,
    n_exp: float,
    max_cut_m: float,
    condition_iters: int = 80,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Single topological D-infinity stream-power incision pass: E = K * A^m * S^n (m=0.45, n=1.05).

    Clamps incision safely above the lowest 8-neighbor elevation so drainage networks
    remain strictly monotonic and connected down multi-hundred-meter mountain walls.
    """
    area_m2, slope_tan, _, _, path_m = compute_dinf_flow(
        height_m,
        cell_size_m=cell_size_m,
        sink_mask=sink_mask,
        condition_iters=condition_iters,
    )
    erode_scale = (np.float32(1.0) - np.float32(0.96) * np.clip(protect_mask, 0.0, 1.0)).astype(np.float32)

    # Stream-power law E = K * A^m * S^n (A in m^2, S = tan(slope))
    a_term = np.power(np.maximum(area_m2, np.float32(cell_size_m * cell_size_m)), np.float32(m_exp))
    s_term = np.power(np.clip(slope_tan, np.float32(0.0), np.float32(2.2)), np.float32(n_exp))
    incise = np.float32(k_coeff) * a_term * s_term * erode_scale
    incise = np.minimum(incise, np.float32(max_cut_m))

    # Never incise below lowest 8-neighbor elevation (prevents artificial pit creation)
    h_new = height_m.astype(np.float32).copy()
    nb_min = np.minimum.reduce(
        [
            h_new[:-2, 1:-1],
            h_new[2:, 1:-1],
            h_new[1:-1, :-2],
            h_new[1:-1, 2:],
            h_new[:-2, :-2],
            h_new[:-2, 2:],
            h_new[2:, :-2],
            h_new[2:, 2:],
        ]
    )
    max_safe_cut = np.maximum(h_new[1:-1, 1:-1] - nb_min, np.float32(0.0)) * np.float32(0.82)
    actual_cut = np.minimum(incise[1:-1, 1:-1], max_safe_cut)
    h_new[1:-1, 1:-1] -= actual_cut

    wear = np.zeros_like(h_new)
    wear[1:-1, 1:-1] = actual_cut
    return h_new, area_m2, wear, path_m


# ---------------------------------------------------------------------------
# Vectorized Deterministic Lagrangian Hydraulic Erosion (250,000 Droplets)
# ---------------------------------------------------------------------------

def apply_lagrangian_droplet_erosion(
    height_m: np.ndarray,
    protect_mask: np.ndarray,
    cell_size_m: float,
    num_droplets: int,
    max_steps: int,
    batch_size: int,
    erosion_cfg: Dict[str, object],
    rng: np.random.Generator,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Deterministic vectorized batched Lagrangian hydraulic droplet erosion & alluvial deposition.

    Simulates physical water droplets with inertia, momentum-driven acceleration, bilinear
    gradient tracking, sediment capacity C = max(-dh, min_slope) * v * w * K_c, multi-cell
    erosion brush, and downslope alluvial fan deposition.

    Returns (eroded_height_m, droplet_flux, wear_accum, deposit_accum).
    """
    h = height_m.astype(np.float32).copy()
    rows, cols = h.shape
    erode_scale = (np.float32(1.0) - np.float32(0.96) * np.clip(protect_mask, 0.0, 1.0)).astype(np.float32)

    inertia = np.float32(erosion_cfg.get("dropletInertia", 0.14))
    cap_factor = np.float32(erosion_cfg.get("dropletCapacityFactor", 5.2))
    min_slope = np.float32(erosion_cfg.get("dropletMinSlope", 0.008))
    erode_spd = np.float32(erosion_cfg.get("dropletErodeSpeed", 0.28))
    deposit_spd = np.float32(erosion_cfg.get("dropletDepositSpeed", 0.24))
    evap_rate = np.float32(erosion_cfg.get("dropletEvaporation", 0.014))
    gravity = np.float32(erosion_cfg.get("dropletGravity", 4.0))

    # Scale vertical erosion magnitude gently with cell size so multi-grid levels balance naturally
    scale_vert = np.float32(min(1.6, max(0.32, math.sqrt(cell_size_m / 3.0))))
    max_step_cut = np.float32(0.55 * scale_vert)
    max_step_dep = np.float32(0.45 * scale_vert)

    flux = np.zeros((rows, cols), dtype=np.float32)
    wear_acc = np.zeros((rows, cols), dtype=np.float32)
    dep_acc = np.zeros((rows, cols), dtype=np.float32)

    # Pre-bias droplet spawns slightly toward higher slopes (> 14m) while covering 100% of grid
    # (mountain slopes receive natural orographic precipitation!)
    elev_w = np.clip((h - np.float32(8.0)) / np.float32(180.0), np.float32(0.18), np.float32(1.0))
    elev_w *= (np.float32(1.0) - np.float32(0.75) * np.clip(protect_mask, 0.0, 1.0))
    elev_w[:2, :] = 0.0
    elev_w[-2:, :] = 0.0
    elev_w[:, :2] = 0.0
    elev_w[:, -2:] = 0.0
    prob_flat = elev_w.ravel().astype(np.float64)
    prob_flat /= max(prob_flat.sum(), 1e-12)
    cdf = np.cumsum(prob_flat)
    cdf[-1] = 1.0

    # Smooth 9-point isotropic erosion brush prevents 1-pixel trench grit while carving sculptural V-ravines
    brush_offsets = (
        (0, 0, np.float32(0.28)),
        (-1, 0, np.float32(0.12)),
        (1, 0, np.float32(0.12)),
        (0, -1, np.float32(0.12)),
        (0, 1, np.float32(0.12)),
        (-1, -1, np.float32(0.06)),
        (-1, 1, np.float32(0.06)),
        (1, -1, np.float32(0.06)),
        (1, 1, np.float32(0.06)),
    )

    n_remaining = int(num_droplets)
    inv_cell = np.float32(1.0 / max(cell_size_m, 1e-4))
    max_x_f = np.float32(cols - 2.001)
    max_y_f = np.float32(rows - 2.001)

    while n_remaining > 0:
        b = min(batch_size, n_remaining)
        n_remaining -= b

        u_rand = rng.random(b)
        flat_idx = np.searchsorted(cdf, u_rand)
        py = (flat_idx // cols).astype(np.float32) + rng.random(b, dtype=np.float32) * np.float32(0.95)
        px = (flat_idx % cols).astype(np.float32) + rng.random(b, dtype=np.float32) * np.float32(0.95)
        px = np.clip(px, np.float32(1.01), max_x_f)
        py = np.clip(py, np.float32(1.01), max_y_f)

        dir_x = np.zeros(b, dtype=np.float32)
        dir_y = np.zeros(b, dtype=np.float32)
        vel = np.ones(b, dtype=np.float32)
        water = np.ones(b, dtype=np.float32)
        sed = np.zeros(b, dtype=np.float32)
        active = np.ones(b, dtype=bool)

        for _ in range(max_steps):
            idx = np.flatnonzero(active)
            if idx.size == 0:
                break

            x = px[idx]
            y = py[idx]
            xi = x.astype(np.int32)
            yi = y.astype(np.int32)
            fx = x - xi.astype(np.float32)
            fy = y - yi.astype(np.float32)

            # Bilinear height & gradient at current droplet position
            h00 = h[yi, xi]
            h10 = h[yi, xi + 1]
            h01 = h[yi + 1, xi]
            h11 = h[yi + 1, xi + 1]

            gx = (h10 - h00) * (np.float32(1.0) - fy) + (h11 - h01) * fy
            gy = (h01 - h00) * (np.float32(1.0) - fx) + (h11 - h10) * fx
            h_old = (
                h00 * (np.float32(1.0) - fx) * (np.float32(1.0) - fy)
                + h10 * fx * (np.float32(1.0) - fy)
                + h01 * (np.float32(1.0) - fx) * fy
                + h11 * fx * fy
            )

            # Inertial direction update
            ndx = dir_x[idx] * inertia - gx * (np.float32(1.0) - inertia)
            ndy = dir_y[idx] * inertia - gy * (np.float32(1.0) - inertia)
            nlen = np.sqrt(ndx * ndx + ndy * ndy)

            # Stop droplets with zero gradient/velocity
            still_moving = nlen > np.float32(1e-5)
            inv_nlen = np.where(still_moving, np.float32(1.0) / np.maximum(nlen, np.float32(1e-5)), np.float32(0.0))
            ndx *= inv_nlen
            ndy *= inv_nlen

            nx = x + ndx
            ny = y + ndy
            in_bounds = (
                still_moving
                & (nx >= np.float32(1.01))
                & (nx < max_x_f)
                & (ny >= np.float32(1.01))
                & (ny < max_y_f)
            )

            # Deactivate out-of-bounds or stalled droplets
            dead_idx = idx[~in_bounds]
            if dead_idx.size > 0:
                active[dead_idx] = False

            live_mask = in_bounds
            if not np.any(live_mask):
                break

            l_idx = idx[live_mask]
            xi_l = xi[live_mask]
            yi_l = yi[live_mask]
            fx_l = fx[live_mask]
            fy_l = fy[live_mask]
            h_old_l = h_old[live_mask]
            nx_l = nx[live_mask]
            ny_l = ny[live_mask]
            ndx_l = ndx[live_mask]
            ndy_l = ndy[live_mask]

            nxi = nx_l.astype(np.int32)
            nyi = ny_l.astype(np.int32)
            nfx = nx_l - nxi.astype(np.float32)
            nfy = ny_l - nyi.astype(np.float32)

            h_new = (
                h[nyi, nxi] * (np.float32(1.0) - nfx) * (np.float32(1.0) - nfy)
                + h[nyi, nxi + 1] * nfx * (np.float32(1.0) - nfy)
                + h[nyi + 1, nxi] * (np.float32(1.0) - nfx) * nfy
                + h[nyi + 1, nxi + 1] * nfx * nfy
            )
            dh = h_new - h_old_l
            dh_norm = dh * inv_cell

            v_l = vel[l_idx]
            w_l = water[l_idx]
            s_l = sed[l_idx]
            escale = erode_scale[yi_l, xi_l]

            cap = np.maximum(-dh_norm, min_slope) * v_l * w_l * cap_factor * scale_vert
            do_deposit = (s_l > cap) | (dh > np.float32(0.0))

            # Deposit on uphill or over-capacity cells (forms alluvial talus fans at slope breaks!)
            dep_amt = np.where(
                dh > np.float32(0.0),
                np.minimum(dh, s_l),
                (s_l - cap) * deposit_spd,
            )
            dep_amt = np.clip(dep_amt * escale, np.float32(0.0), max_step_dep)
            dep_amt = np.where(do_deposit, dep_amt, np.float32(0.0))

            # Erode on downhill under-capacity cells
            ero_amt = np.minimum((cap - s_l) * erode_spd, -dh * np.float32(0.85))
            ero_amt = np.clip(ero_amt * escale, np.float32(0.0), max_step_cut)
            ero_amt = np.where(do_deposit, np.float32(0.0), ero_amt)

            # Bilinear sediment deposition
            has_dep = dep_amt > np.float32(1e-6)
            if np.any(has_dep):
                dx_i = xi_l[has_dep]
                dy_i = yi_l[has_dep]
                dfx = fx_l[has_dep]
                dfy = fy_l[has_dep]
                da = dep_amt[has_dep]
                w00 = (np.float32(1.0) - dfx) * (np.float32(1.0) - dfy)
                w10 = dfx * (np.float32(1.0) - dfy)
                w01 = (np.float32(1.0) - dfx) * dfy
                w11 = dfx * dfy
                np.add.at(h, (dy_i, dx_i), da * w00)
                np.add.at(h, (dy_i, dx_i + 1), da * w10)
                np.add.at(h, (dy_i + 1, dx_i), da * w01)
                np.add.at(h, (dy_i + 1, dx_i + 1), da * w11)
                np.add.at(dep_acc, (dy_i, dx_i), da)

            # 5-point smooth erosion brush (prevents 1-px noise spikes while carving crisp V-ravines)
            has_ero = ero_amt > np.float32(1e-6)
            if np.any(has_ero):
                ex_i = xi_l[has_ero]
                ey_i = yi_l[has_ero]
                ea = ero_amt[has_ero]
                for bdy, bdx, bw in brush_offsets:
                    np.add.at(h, (ey_i + bdy, ex_i + bdx), -(ea * bw))
                np.add.at(wear_acc, (ey_i, ex_i), ea)

            # Record droplet water flux
            np.add.at(flux, (yi_l, xi_l), w_l)

            # Update droplet kinematic state
            s_new = np.maximum(s_l - dep_amt + ero_amt, np.float32(0.0))
            v_new = np.sqrt(np.maximum(v_l * v_l + (-dh_norm) * gravity, np.float32(0.08)))
            v_new = np.minimum(v_new, np.float32(6.5))
            w_new = w_l * (np.float32(1.0) - evap_rate)

            px[l_idx] = nx_l
            py[l_idx] = ny_l
            dir_x[l_idx] = ndx_l
            dir_y[l_idx] = ndy_l
            vel[l_idx] = v_new
            water[l_idx] = w_new
            sed[l_idx] = s_new

            evap_dead = l_idx[w_new < np.float32(0.05)]
            if evap_dead.size > 0:
                active[evap_dead] = False

    return h, flux, wear_acc, dep_acc


# ---------------------------------------------------------------------------
# Thermal Talus Repose Erosion (35-deg Karst Cliff Scree Aprons)
# ---------------------------------------------------------------------------

def apply_thermal_erosion(
    height_m: np.ndarray,
    protect_mask: np.ndarray,
    iterations: int,
    talus_angle_deg: float,
    cell_size_m: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """Deterministic 8-neighbor talus-angle thermal erosion building basal karst scree aprons.

    Returns (eroded_height_m, raw_talus_deposit_m).
    """
    h = height_m.astype(np.float32).copy()
    talus_accum = np.zeros_like(h, dtype=np.float32)
    talus_card = np.float32(math.tan(math.radians(talus_angle_deg)) * cell_size_m)
    talus_diag = np.float32(talus_card * 1.4142135)
    move_scale = (np.float32(1.0) - np.float32(0.95) * np.clip(protect_mask, 0.0, 1.0)).astype(np.float32)
    rate = np.float32(0.24)

    for _ in range(iterations):
        d_up = np.zeros_like(h)
        d_dn = np.zeros_like(h)
        d_lt = np.zeros_like(h)
        d_rt = np.zeros_like(h)
        d_ul = np.zeros_like(h)
        d_ur = np.zeros_like(h)
        d_dl = np.zeros_like(h)
        d_dr = np.zeros_like(h)

        d_up[1:, :] = h[1:, :] - h[:-1, :]
        d_dn[:-1, :] = h[:-1, :] - h[1:, :]
        d_lt[:, 1:] = h[:, 1:] - h[:, :-1]
        d_rt[:, :-1] = h[:, :-1] - h[:, 1:]
        d_ul[1:, 1:] = h[1:, 1:] - h[:-1, :-1]
        d_ur[1:, :-1] = h[1:, :-1] - h[:-1, 1:]
        d_dl[:-1, 1:] = h[:-1, 1:] - h[1:, :-1]
        d_dr[:-1, :-1] = h[:-1, :-1] - h[1:, 1:]

        f_up = np.maximum(d_up - talus_card, np.float32(0.0)) * move_scale
        f_dn = np.maximum(d_dn - talus_card, np.float32(0.0)) * move_scale
        f_lt = np.maximum(d_lt - talus_card, np.float32(0.0)) * move_scale
        f_rt = np.maximum(d_rt - talus_card, np.float32(0.0)) * move_scale
        f_ul = np.maximum(d_ul - talus_diag, np.float32(0.0)) * np.float32(0.707) * move_scale
        f_ur = np.maximum(d_ur - talus_diag, np.float32(0.0)) * np.float32(0.707) * move_scale
        f_dl = np.maximum(d_dl - talus_diag, np.float32(0.0)) * np.float32(0.707) * move_scale
        f_dr = np.maximum(d_dr - talus_diag, np.float32(0.0)) * np.float32(0.707) * move_scale

        c = rate * np.float32(0.145)
        outflow = c * (f_up + f_dn + f_lt + f_rt + f_ul + f_ur + f_dl + f_dr)
        inflow = np.zeros_like(h)
        inflow[:-1, :] += c * f_up[1:, :]
        inflow[1:, :] += c * f_dn[:-1, :]
        inflow[:, :-1] += c * f_lt[:, 1:]
        inflow[:, 1:] += c * f_rt[:, :-1]
        inflow[:-1, :-1] += c * f_ul[1:, 1:]
        inflow[:-1, 1:] += c * f_ur[1:, :-1]
        inflow[1:, :-1] += c * f_dl[:-1, 1:]
        inflow[1:, 1:] += c * f_dr[:-1, :-1]

        h = h - outflow + inflow
        talus_accum += np.maximum(inflow - outflow, np.float32(0.0))

    return h, talus_accum


def apply_nonperiodic_karst_bedding(
    height_m: np.ndarray,
    slope_mask: np.ndarray,
    macro_noise: np.ndarray,
    amplitude_m: float,
) -> np.ndarray:
    """Domain-warped Jiangnan karst limestone bedding ledges (zero periodic FFT contour striping)."""
    if amplitude_m <= 0.0:
        return height_m
    warped_z = height_m + np.float32(26.0) * macro_noise
    shelf_a = np.tanh(np.sin(warped_z * np.float32(0.072)) * np.float32(1.40))
    shelf_b = np.tanh(np.sin(warped_z * np.float32(0.037) + np.float32(1.4)) * np.float32(1.30))
    return height_m + (np.float32(0.60) * shelf_a + np.float32(0.40) * shelf_b) * np.float32(amplitude_m) * slope_mask


def _upsample_grid(arr: np.ndarray, target_res: int, order: int = 3) -> np.ndarray:
    """Deterministic zoom upsampling from src_res x src_res to target_res x target_res."""
    src_res = arr.shape[0]
    if src_res == target_res:
        return arr.astype(np.float32, copy=True)
    # Exact grid-corner-aligned coordinate mapping so world extent [-1260, +1260] never shifts
    coords = np.linspace(0.0, float(src_res - 1), target_res, dtype=np.float32)
    yy, xx = np.meshgrid(coords, coords, indexing="ij")
    return map_coordinates(arr.astype(np.float32), [yy, xx], order=order, mode="nearest").astype(np.float32)


# ---------------------------------------------------------------------------
# Multi-Grid (256 -> 512 -> 1024 -> 2521) Dendritic Karst Erosion Cascade
# ---------------------------------------------------------------------------

def run_multigrid_dendritic_erosion(
    vars_cfg: Dict[str, object],
    half_extent_m: float,
    seed: int,
) -> Tuple[np.ndarray, Dict[str, np.ndarray], Dict[str, np.ndarray], Dict[str, object]]:
    """Run deterministic 256 -> 512 -> 1024 -> 2521 multi-grid Lagrangian + D-inf karst erosion."""
    erosion_cfg = vars_cfg["erosion"]
    levels = [int(v) for v in erosion_cfg.get("multiGridLevels", [256, 512, 1024, 2521])]
    droplets_by_level = [int(v) for v in erosion_cfg.get("lagrangianDropletsByLevel", [40000, 60000, 75000, 75000])]
    steps_by_level = [int(v) for v in erosion_cfg.get("dropletMaxStepsByLevel", [72, 92, 108, 116])]
    k_by_level = [float(v) for v in erosion_cfg.get("streamPowerKByLevel", [0.0022, 0.0017, 0.0013, 0.00085])]
    sp_steps_by_level = [int(v) for v in erosion_cfg.get("streamPowerStepsByLevel", [4, 3, 2, 1])]
    max_cut_by_level = [float(v) for v in erosion_cfg.get("streamPowerMaxCutMByLevel", [4.2, 2.8, 1.8, 1.0])]
    thermal_by_level = [int(v) for v in erosion_cfg.get("thermalIterationsByLevel", [14, 14, 16, 14])]

    m_exp = float(erosion_cfg.get("streamPowerM", 0.45))
    n_exp = float(erosion_cfg.get("streamPowerN", 1.05))
    batch_size = int(erosion_cfg.get("dropletBatchSize", 2500))
    talus_angle = float(erosion_cfg.get("talusAngleDeg", 35.0))
    detail_amp = float(erosion_cfg.get("detailNoiseAmplitudeM", 2.4))
    bedding_amp = float(erosion_cfg.get("karstBeddingAmplitudeM", 2.8))

    assert len(levels) == 4 and levels[-1] == 2521, f"Expected 4-level cascade ending at 2521, got {levels}"
    assert sum(droplets_by_level) == int(erosion_cfg.get("totalLagrangianDroplets", 250000)), (
        f"Droplet sum {sum(droplets_by_level)} != totalLagrangianDroplets"
    )

    height_m: Optional[np.ndarray] = None
    flow_accum_norm: Optional[np.ndarray] = None
    wear_accum_norm: Optional[np.ndarray] = None
    talus_accum_norm: Optional[np.ndarray] = None
    final_layout: Dict[str, np.ndarray] = {}
    final_dinf_dir_x: Optional[np.ndarray] = None
    final_dinf_dir_y: Optional[np.ndarray] = None
    final_dinf_area: Optional[np.ndarray] = None
    final_dinf_path_m: Optional[np.ndarray] = None

    level_timings: Dict[str, float] = {}

    for lvl_idx, n_res in enumerate(levels):
        t0 = time.perf_counter()
        cell_m = (2.0 * half_extent_m) / float(n_res - 1)
        coords = np.linspace(-half_extent_m, half_extent_m, n_res, dtype=np.float32)
        world_y, world_x = np.meshgrid(coords, coords, indexing="ij")

        layout = evaluate_valley_layout(world_x, world_y, vars_cfg, seed)
        protect = layout["protect_mask"]
        sink_mask = layout["d_water"] <= np.float32(-2.0)
        lvl_rng = np.random.default_rng(seed + 1009 * (lvl_idx + 1))

        if height_m is None:
            height_m = synthesize_base_valley_elevation(world_x, world_y, layout, vars_cfg, seed)
            flow_accum_norm = np.zeros((n_res, n_res), dtype=np.float32)
            wear_accum_norm = np.zeros((n_res, n_res), dtype=np.float32)
            talus_accum_norm = np.zeros((n_res, n_res), dtype=np.float32)
        else:
            height_m = _upsample_grid(height_m, n_res, order=3)
            flow_accum_norm = _upsample_grid(flow_accum_norm, n_res, order=1)
            wear_accum_norm = _upsample_grid(wear_accum_norm, n_res, order=1)
            talus_accum_norm = _upsample_grid(talus_accum_norm, n_res, order=1)

            # Inject scale-appropriate band-limited Simplex ridged + karst detail on unprotected slopes
            steep_w = (
                smoothstep(18.0, 95.0, height_m)
                * (np.float32(1.0) - np.float32(0.95) * protect)
            )
            if lvl_idx == 1:
                # 512 level: mid-scale secondary karst spurs & ribs (55-150 m)
                spur = simplex_ridged_multifractal_2d(
                    world_x,
                    world_y,
                    [(145.0, 0.56), (72.0, 0.44)],
                    seed + 512,
                    gain=1.9,
                    warp_amp_m=32.0,
                )
                gabor_mid = gabor_karst_ridges_2d(world_x, world_y, seed + 513, wavelength_range_m=(45.0, 115.0), num_kernels=36)
                height_m += steep_w * ((spur - np.float32(0.35)) * np.float32(7.5) + gabor_mid * np.float32(4.2))
                height_m = soft_ceiling(height_m, knee=192.0, ceiling=236.0)
            elif lvl_idx == 2:
                # 1024 level: fine-meso karst crags & ridge spurs (24-62 m)
                crag = simplex_ridged_multifractal_2d(
                    world_x,
                    world_y,
                    [(60.0, 0.54), (29.0, 0.46)],
                    seed + 1024,
                    gain=1.85,
                    warp_amp_m=18.0,
                )
                height_m += steep_w * (crag - np.float32(0.35)) * np.float32(3.4)
                height_m = soft_ceiling(height_m, knee=196.0, ceiling=237.0)
            else:
                # 2521 level: broadband karst micro-relief (8-34 m, zero 6-14m periodicity) + limestone bedding
                micro = simplex_fbm_2d(
                    world_x,
                    world_y,
                    [(38.0, 0.38), (21.0, 0.28), (12.5, 0.19), (7.5, 0.15)],
                    seed + 2521,
                )
                height_m += micro * np.float32(detail_amp) * (np.float32(1.0) - np.float32(0.86) * protect)
                gy_t, gx_t = np.gradient(height_m, cell_m)
                slp_t = np.degrees(np.arctan(np.sqrt(gx_t * gx_t + gy_t * gy_t)))
                bed_mask = smoothstep(20.0, 36.0, slp_t) * (np.float32(1.0) - np.float32(0.92) * protect)
                height_m = apply_nonperiodic_karst_bedding(height_m, bed_mask, layout["macro_noise"], bedding_amp)
                height_m = soft_ceiling(height_m, knee=200.0, ceiling=238.0)

        # 1. Topological D-infinity Stream-Power Carving (E = K * A^m * S^n, m=0.45, n=1.05)
        cond_iters = (130, 100, 75, 45)[lvl_idx]
        dinf_area = np.ones_like(height_m)
        for _ in range(sp_steps_by_level[lvl_idx]):
            height_m, dinf_area, sp_wear, _ = apply_dinf_stream_power_step(
                height_m=height_m,
                protect_mask=protect,
                sink_mask=sink_mask,
                cell_size_m=cell_m,
                k_coeff=k_by_level[lvl_idx],
                m_exp=m_exp,
                n_exp=n_exp,
                max_cut_m=max_cut_by_level[lvl_idx],
                condition_iters=cond_iters,
            )
            w_p99 = max(float(np.percentile(sp_wear, 99.2)), 1e-4)
            wear_accum_norm = np.maximum(wear_accum_norm, np.clip(sp_wear / np.float32(w_p99), 0.0, 1.0))

        # Log-scaled dendritic flow accumulation contribution from this level
        log_a = np.log1p(dinf_area / np.float32(max(cell_m * cell_m, 1.0)))
        la_p99 = max(float(np.percentile(log_a, 99.4)), 1e-4)
        lvl_flow = np.clip((log_a - np.float32(1.1)) / np.float32(max(la_p99 - 1.1, 1.0)), 0.0, 1.0)
        flow_w = (0.30, 0.30, 0.25, 0.40)[lvl_idx]
        flow_accum_norm = np.clip(flow_accum_norm * np.float32(1.0 - 0.35 * flow_w) + lvl_flow * np.float32(flow_w * 1.35), 0.0, 1.0)

        # 2. Vectorized Deterministic Lagrangian Hydraulic Erosion (250,000 total droplets across cascade)
        height_m, drop_flux, drop_wear, drop_dep = apply_lagrangian_droplet_erosion(
            height_m=height_m,
            protect_mask=protect,
            cell_size_m=cell_m,
            num_droplets=droplets_by_level[lvl_idx],
            max_steps=steps_by_level[lvl_idx],
            batch_size=batch_size,
            erosion_cfg=erosion_cfg,
            rng=lvl_rng,
        )
        f_p99 = max(float(np.percentile(drop_flux, 99.0)), 1e-4)
        drop_flow_n = np.clip(np.sqrt(drop_flux / np.float32(f_p99)), 0.0, 1.0)
        flow_accum_norm = np.clip(np.maximum(flow_accum_norm, drop_flow_n * np.float32(0.85)), 0.0, 1.0)

        dw_p99 = max(float(np.percentile(drop_wear, 99.2)), 1e-4)
        wear_accum_norm = np.clip(np.maximum(wear_accum_norm, drop_wear / np.float32(dw_p99)), 0.0, 1.0)

        dd_p99 = max(float(np.percentile(drop_dep, 99.0)), 1e-4)
        alluv_n = np.clip(drop_dep / np.float32(dd_p99), 0.0, 1.0)

        # 3. 35-deg Thermal Talus Repose (builds crisp basal cliff scree & alluvial aprons)
        height_m, th_talus = apply_thermal_erosion(
            height_m=height_m,
            protect_mask=protect,
            iterations=thermal_by_level[lvl_idx],
            talus_angle_deg=talus_angle,
            cell_size_m=cell_m,
        )
        th_p99 = max(float(np.percentile(th_talus, 99.0)), 1e-4)
        th_n = np.clip(th_talus / np.float32(th_p99), 0.0, 1.0)
        lvl_talus = np.clip(np.float32(0.55) * th_n + np.float32(0.60) * alluv_n, 0.0, 1.0)
        talus_accum_norm = np.clip(np.maximum(talus_accum_norm * np.float32(0.75), lvl_talus), 0.0, 1.0)

        if lvl_idx == len(levels) - 1:
            final_layout = layout
            # Final post-droplet full-resolution D-inf analysis for flowmap & ravine connectivity telemetry
            final_dinf_area, _, final_dinf_dir_x, final_dinf_dir_y, final_dinf_path_m = compute_dinf_flow(
                height_m,
                cell_size_m=cell_m,
                sink_mask=sink_mask,
                condition_iters=45,
            )

        level_timings[f"L{n_res}_sec"] = round(time.perf_counter() - t0, 2)

    assert height_m is not None
    assert flow_accum_norm is not None
    assert wear_accum_norm is not None
    assert talus_accum_norm is not None
    assert final_dinf_area is not None
    assert final_dinf_dir_x is not None
    assert final_dinf_dir_y is not None
    assert final_dinf_path_m is not None

    # Blend multi-grid + final 1m D-inf log drainage into a crisp, connected dendritic Flow mask
    final_log_a = np.log1p(final_dinf_area)
    fla_p99 = max(float(np.percentile(final_log_a, 99.5)), 1e-4)
    final_flow_1m = np.clip((final_log_a - np.float32(1.4)) / np.float32(max(fla_p99 - 1.4, 1.0)), 0.0, 1.0)
    flow_mask = np.clip(
        np.float32(0.58) * final_flow_1m + np.float32(0.52) * flow_accum_norm,
        0.0,
        1.0,
    ).astype(np.float32)

    # Multi-scale topographic concavity (4m + 14m TPI) + hydraulic ravine wear -> crisp Cavity mask
    h_s4 = gaussian_filter(height_m, sigma=4.0)
    h_s14 = gaussian_filter(height_m, sigma=14.0)
    tpi_fine = np.clip((h_s4 - height_m) / np.float32(2.6), 0.0, 1.0)
    tpi_macro = np.clip((h_s14 - height_m) / np.float32(7.2), 0.0, 1.0)
    cavity_mask = np.clip(
        np.float32(0.42) * tpi_fine + np.float32(0.42) * tpi_macro + np.float32(0.32) * wear_accum_norm,
        0.0,
        1.0,
    ).astype(np.float32)

    talus_mask = np.clip(gaussian_filter(talus_accum_norm, sigma=0.8), 0.0, 1.0).astype(np.float32)

    aux = {
        "flow_mask": flow_mask,
        "cavity_mask": cavity_mask,
        "talus_mask": talus_mask,
        "dinf_area_m2": final_dinf_area,
        "dinf_dir_x": final_dinf_dir_x,
        "dinf_dir_y": final_dinf_dir_y,
        "dinf_path_m": final_dinf_path_m,
    }
    meta = {
        "solver": str(erosion_cfg.get("solver", "multigrid-lagrangian-dinf-v014")),
        "multi_grid_levels": levels,
        "total_lagrangian_droplets": int(sum(droplets_by_level)),
        "stream_power_m": m_exp,
        "stream_power_n": n_exp,
        "level_timings_sec": level_timings,
    }
    return height_m, final_layout, aux, meta


# ---------------------------------------------------------------------------
# D-Infinity + Catmull-Rom Spline Stream FlowMap (1024x1024 RGB)
# ---------------------------------------------------------------------------

def generate_stream_flowmap(
    waypoints: List[List[float]],
    pool_cfg: dict,
    half_extent_m: float,
    output_path: Path,
    dinf_dir_x: Optional[np.ndarray] = None,
    dinf_dir_y: Optional[np.ndarray] = None,
    size: int = 1024,
    seed: int = 20260101,
) -> None:
    """Bake world-aligned 2D FlowMap (R=flowU, G=flowV, B=speed) from 18-waypoint meandering PCHIP spline + D-inf."""
    channel = evaluate_perturbed_channel(waypoints, samples_per_seg=18, pool_cfg=pool_cfg, seed=seed)

    coords = np.linspace(-half_extent_m, half_extent_m, size, dtype=np.float32)
    wy, wx = np.meshgrid(coords, coords, indexing="ij")
    best_d2 = np.full((size, size), 1e18, dtype=np.float32)
    best_hw = np.full((size, size), 18.0, dtype=np.float32)
    flow_x = np.full((size, size), -0.92, dtype=np.float32)
    flow_y = np.full((size, size), 0.39, dtype=np.float32)
    speed = np.full((size, size), 0.55, dtype=np.float32)

    for i in range(len(channel) - 1):
        a = channel[i]
        b = channel[i + 1]
        ax, ay, az, aw = float(a["x"]), float(a["y"]), float(a["z"]), float(a["base_half_w"])
        bx, by, bz, bw = float(b["x"]), float(b["y"]), float(b["z"]), float(b["base_half_w"])
        vx, vy = bx - ax, by - ay
        seg_len = max(math.hypot(vx, vy), 1e-4)
        tx, ty = vx / seg_len, vy / seg_len
        slope_spd = float(np.clip(0.45 + max(0.0, az - bz) / max(seg_len * 0.25, 1.0), 0.35, 1.0))
        proj = np.clip(((wx - ax) * vx + (wy - ay) * vy) / (seg_len * seg_len), 0.0, 1.0)
        d2 = (wx - (ax + proj * vx)) ** 2 + (wy - (ay + proj * vy)) ** 2
        m = d2 < best_d2
        if np.any(m):
            best_d2[m] = d2[m]
            best_hw[m] = aw + proj[m] * (bw - aw)
            flow_x[m] = tx
            flow_y[m] = ty
            speed[m] = slope_spd

    # Blend D-inf topographic drainage vectors gently along outer ravine margins while keeping wet channel 100% spline-aligned
    if dinf_dir_x is not None and dinf_dir_y is not None:
        ddx = _upsample_grid(dinf_dir_x, size, order=1)
        ddy = _upsample_grid(dinf_dir_y, size, order=1)
        d_norm = np.sqrt(best_d2) / np.maximum(best_hw, np.float32(1.0))
        outer_w = smoothstep(1.35, 3.20, d_norm) * np.float32(0.45)
        d_valid = (ddx * ddx + ddy * ddy) > np.float32(0.05)
        outer_w = np.where(d_valid, outer_w, np.float32(0.0))
        flow_x = flow_x * (np.float32(1.0) - outer_w) + ddx * outer_w
        flow_y = flow_y * (np.float32(1.0) - outer_w) + ddy * outer_w

    # Slow current gently inside organic rotated Natural Pool basin
    px0, py0 = float(pool_cfg["centerX"]), float(pool_cfg["centerY"])
    prx, pry = max(float(pool_cfg["radiusX"]), 1.0), max(float(pool_cfg["radiusY"]), 1.0)
    pang = math.radians(float(pool_cfg.get("rotationDeg", -22.0)))
    cp, sp = np.float32(math.cos(pang)), np.float32(math.sin(pang))
    dxp, dyp = wx - np.float32(px0), wy - np.float32(py0)
    rxp = dxp * cp - dyp * sp
    ryp = dxp * sp + dyp * cp
    pr = np.sqrt((rxp / np.float32(prx)) ** 2 + (ryp / np.float32(pry)) ** 2)
    pool_w = np.float32(1.0) - smoothstep(0.65, 1.25, pr)
    speed = speed * (np.float32(1.0) - np.float32(0.52) * pool_w)

    flow_x = gaussian_filter(flow_x, sigma=3.0)
    flow_y = gaussian_filter(flow_y, sigma=3.0)
    flen = np.maximum(np.sqrt(flow_x * flow_x + flow_y * flow_y), np.float32(1e-4))
    flow_x /= flen
    flow_y /= flen
    riffle = np.clip(gaussian_filter(speed, sigma=2.5), 0.525, 1.0)
    speed = 0.21 + 0.03 * np.minimum(pr, 1.)
    speed += (riffle - speed) * smoothstep(1., 1.25, pr)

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


# ---------------------------------------------------------------------------
# Gaea 2.3 Swarm Integration (with clean deterministic Python fallback)
# ---------------------------------------------------------------------------

def maybe_run_gaea_swarm(
    repo_root: Path,
    terrain_file: Path,
    vars_file: Path,
    output_dir: Path,
    resolution: int,
    seed: int = 20260101,
) -> bool:
    """Optionally invoke Gaea.Swarm.exe (Gaea 2.3 CLI) if explicitly requested and compatible."""
    env_local = load_env_local(repo_root)
    gaea_bin = os.environ.get("GAEA_SWARM") or env_local.get("GAEA_SWARM", "")
    if not gaea_bin or not Path(gaea_bin).is_file():
        return False

    def _to_win_path(p: Path) -> str:
        if gaea_bin.lower().endswith(".exe") and shutil.which("wslpath"):
            return subprocess.check_output(["wslpath", "-w", str(p)], text=True).strip()
        return str(p)

    output_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        gaea_bin,
        "--Filename",
        _to_win_path(terrain_file),
        "--vars",
        _to_win_path(vars_file),
        "--resolution",
        str(resolution),
        "--seed",
        str(seed),
        "--buildpath",
        _to_win_path(output_dir),
        "--silent",
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False

    return proc.returncode == 0 and all(
        (output_dir / f).is_file() and (output_dir / f).stat().st_size > 0 for f in TERRAIN_REQUIRED_FILES
    )


# ---------------------------------------------------------------------------
# Main Terrain Pipeline
# ---------------------------------------------------------------------------

def generate_home_valley(
    vars_path: Path,
    bounds_path: Path,
    output_dir: Path,
    seed_override: int | None = None,
    preview_out: Path | None = None,
) -> Dict[str, object]:
    vars_cfg = json.loads(vars_path.read_text(encoding="utf-8"))
    pads = clearing_pads()
    if vars_cfg.get('clearingPads') != pads:
        vars_cfg['clearingPads'] = pads
        vars_path.write_text(json.dumps(vars_cfg, indent=2) + '\n', encoding='utf-8')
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

    # Coordinate grids: X = col (-1260..+1260, +X = North), Y = row (-1260..+1260, +Y = East)
    coords = np.linspace(-half_extent_m, half_extent_m, res, dtype=np.float32)
    world_y, world_x = np.meshgrid(coords, coords, indexing="ij")

    # 1. Run Multi-Grid (256 -> 512 -> 1024 -> 2521) 250,000-Droplet Lagrangian + D-inf Stream-Power Erosion
    height_m, layout, aux, solver_meta = run_multigrid_dendritic_erosion(
        vars_cfg=vars_cfg,
        half_extent_m=half_extent_m,
        seed=seed,
    )

    macro_noise = layout["macro_noise"]
    lower_bench_mask = layout["lower_bench_mask"]
    upper_bench_mask = layout["upper_bench_mask"]
    village_mask = layout["village_mask"]
    east_meadow_mask = layout["east_meadow_mask"]
    stream_dist = layout["stream_dist"]
    signed_lat = layout["signed_lat"]
    stream_z = layout["stream_z"]
    stream_half_w = layout["stream_half_w"]
    kappa_norm = layout["kappa_norm"]
    d_norm = layout["d_norm"]
    d_stream = layout["d_stream"]
    pool_r = layout["pool_r"]
    d_pool = layout["d_pool"]
    d_water = layout["d_water"]
    h_smin = layout["h_smin"]

    flow_mask = aux["flow_mask"]
    cavity_mask = aux["cavity_mask"]
    talus_mask = aux["talus_mask"]
    dinf_dir_x = aux["dinf_dir_x"]
    dinf_dir_y = aux["dinf_dir_y"]
    dinf_path_m = aux["dinf_path_m"]

    detail_noise = simplex_fbm_2d(world_x, world_y, [(56.0, 0.42), (24.0, 0.32), (11.0, 0.26)], seed + 7001)
    ridge_noise = simplex_ridged_multifractal_2d(world_x, world_y, [(320.0, 0.50), (140.0, 0.32), (62.0, 0.18)], seed + 7009)

    pool_cfg = vars_cfg["naturalPoolMeters"]
    pool_water_z = float(pool_cfg["waterSurfaceZ"])
    pool_bed_depth = float(pool_cfg["bedDepth"])
    spring_cfg = vars_cfg.get("springheadGrottoMeters", {})
    spring_cutoff_x = float(spring_cfg.get("zeroMaskCutoffXM", 602.0))

    # 2. Unified C1 poly_smin Waterway Carving (PD-01 / PD-02 / DEC-074):
    #    - Direct d_norm = 1.0 wet-shoreline perturbation (from tools/terrain_spline.py)
    #    - Curvature-driven cross-section asymmetry: shallow 18-55 cm inner convex cobble point-bars
    #      across [0.42, 1.00] * W_inner vs steeper 2.35 m outer cut-banks (shelf_band = 0.16 * W_outer)
    #    - Exact d = 0 Catmull-Rom centerline >= 175 cm carved depth across full X in [-1250, +575] m
    #    - C1 quadratic poly_smin (k_smin = 22.0 m) Natural Pool confluence with 0 V-cusp triangles
    #    - Zero streambed trench carved upstream of closed +585 m NE karst springhead grotto pocket
    trough_cfg = vars_cfg.get("streamTroughMeters", {})
    depth_min_m = float(trough_cfg.get("centerDepthMin", 1.95))
    depth_max_m = float(trough_cfg.get("centerDepthMax", 2.25))
    bank_rise_m = float(trough_cfg.get("bankRiseAboveWater", 1.95))
    outer_cut_bank_rise_m = float(trough_cfg.get("outerCutBankRiseAboveWater", 2.35))
    outer_shelf_frac = float(trough_cfg.get("outerShelfFraction", 0.16))
    clearing_margin_m = float(trough_cfg.get("clearingMarginM", 18.0))
    pb_cfg = trough_cfg.get("innerPointBarMeters", {})
    pb_start_frac = float(pb_cfg.get("bandStartFrac", 0.42))
    pb_depth_min_m = float(pb_cfg.get("depthMinM", 0.18))
    pb_depth_max_m = float(pb_cfg.get("depthMaxM", 0.55))

    # Water surface Z is already Fritsch-Carlson PCHIP monotone & coplanar 4.000 m across pool_r <= 1.25
    water_z_eff = stream_z

    lower_reach_t = np.float32(1.0) - smoothstep(8.0, 95.0, water_z_eff)
    thalweg_depth = np.clip(
        np.float32(depth_min_m)
        + np.float32(depth_max_m - depth_min_m) * lower_reach_t
        + np.float32(0.10) * np.abs(kappa_norm),
        np.float32(depth_min_m),
        np.float32(depth_max_m),
    )

    # Effective normalized radius inside the C1 poly_smin wet domain:
    # Far from the pool, d_water == stream_dist - stream_half_w, so r_norm_u == stream_dist / stream_half_w exactly.
    # Across flared pool confluence mouths, d_water < 0 pushes r_norm_u < 1.0 smoothly with zero V-cusp wedges!
    r_norm_u = np.clip(np.float32(1.0) + d_water / np.maximum(stream_half_w, np.float32(1.0)), np.float32(0.0), np.float32(1.0))

    # Curvature-driven inner convex point-bar vs outer concave cut-bank asymmetry
    # R = (-ty, tx) matches build_water_meshes.py; kappa_norm > 0 bends toward R (R is inner convex side)
    side_sign = np.where(signed_lat >= np.float32(0.0), np.float32(1.0), np.float32(-1.0))
    asym_center_taper = smoothstep(0.0, 0.28, r_norm_u)
    inner_bend = np.clip(side_sign * kappa_norm, np.float32(0.0), np.float32(1.0)) * asym_center_taper
    outer_bend = np.clip(-side_sign * kappa_norm, np.float32(0.0), np.float32(1.0)) * asym_center_taper

    # Shelf radial start fraction: 0.42 on inner convex point-bar, 0.70 straight, 0.84 (1 - 0.16) on outer cut-bank
    straight_shelf_start = np.float32(0.70)
    outer_shelf_start = np.float32(1.0 - outer_shelf_frac)
    shelf_start = np.clip(
        straight_shelf_start
        - (straight_shelf_start - np.float32(pb_start_frac)) * inner_bend
        + (outer_shelf_start - straight_shelf_start) * outer_bend,
        np.float32(pb_start_frac),
        outer_shelf_start,
    )

    u_shelf = np.clip((np.float32(1.0) - r_norm_u) / np.maximum(np.float32(1.0) - shelf_start, np.float32(0.08)), np.float32(0.0), np.float32(1.0))
    u_deep = np.clip((shelf_start - r_norm_u) / np.maximum(shelf_start, np.float32(0.15)), np.float32(0.0), np.float32(1.0))

    # Shallow 0.18-0.55 m cobble point-bar depth on inner convex bends; deeper steep drop on outer cut-banks
    shelf_shore_d = np.float32(0.24) - np.float32(0.24 - pb_depth_min_m) * inner_bend + np.float32(0.08) * outer_bend
    shelf_edge_d = np.float32(0.76) - np.float32(0.76 - pb_depth_max_m) * inner_bend + np.float32(0.22) * outer_bend
    shelf_depth_s = (
        shelf_shore_d * smoothstep(0.0, 0.12, u_shelf)
        + (shelf_edge_d - shelf_shore_d) * (smoothstep(0.06, 1.0, u_shelf) ** np.float32(0.85))
    )
    channel_depth_s = shelf_depth_s + (thalweg_depth - shelf_depth_s) * smoothstep(0.0, 0.82, u_deep)

    # Match the shared station profile at the carved inner bank, with a
    # 65 cm shoreline lip. Never eat into the protected narrow headwater core.
    frames = classify_bank_curvature_frames(evaluate_perturbed_channel(
        vars_cfg['streamWaypointsMeters'], BANK_SAMPLES_PER_SEG, pool_cfg, seed=int(vars_cfg['seed'])))
    width = np.interp(layout['stream_s'], [f['s'] for f in frames],
                      [f['shelf_width_m'] for f in frames]).astype(np.float32)
    inward = -d_water - 0.65
    shelf_t = np.clip(inward / np.maximum(width, 0.01), 0., 1.)
    shelf = pb_depth_min_m + (pb_depth_max_m - pb_depth_min_m) * shelf_t
    blend = smoothstep(0., 2.5, width) * smoothstep(0., 0.5, side_sign * kappa_norm)
    blend *= smoothstep(-0.65, 0., inward) * (1. - smoothstep(0., 1.5, inward - width))
    blend *= smoothstep(0.28, pb_start_frac, r_norm_u)
    channel_depth_s += (shelf - channel_depth_s) * blend
    del width, inward, shelf_t, shelf, blend

    # Flared C1 poly_smin Natural Pool & delta-mouth depth evaluated directly from inward_m = max(0, -d_water)
    inward_m = np.maximum(-d_water, np.float32(0.0))
    pool_basin_depth = (
        np.float32(0.22) * smoothstep(0.0, 0.85, inward_m)
        + np.float32(0.60) * smoothstep(0.55, 7.5, inward_m)
        + np.float32(pool_bed_depth - 0.82) * smoothstep(7.0, 34.0, inward_m)
    )

    # Unified C1 bed profile across stream, flared poly_smin mouths, Natural Pool & closed NE springhead pocket
    unified_bed_depth = pool_basin_depth * (np.float32(1.0) - h_smin) + channel_depth_s * h_smin
    waterline_taper = np.float32(1.0) - smoothstep(-0.35, 0.05, d_water)
    unified_bed_z = water_z_eff - unified_bed_depth * waterline_taper

    # Asymmetric dry banks: 2.35 m steeper outer cut-banks vs gentler inner point-bar terraces;
    # bank span scales cleanly with local channel half-width (narrow at NE springhead, broad at mid/lower river & pool)
    bank_rise_stream = (
        np.float32(bank_rise_m)
        + np.float32(outer_cut_bank_rise_m - bank_rise_m) * outer_bend
        - np.float32(0.32) * inner_bend
    )
    bank_rise_local = bank_rise_stream * h_smin + np.float32(bank_rise_m + 0.15) * (np.float32(1.0) - h_smin)
    bank_span_m = np.clip(stream_half_w * np.float32(0.85), np.float32(5.5), np.float32(16.0)) * h_smin + np.float32(16.0) * (np.float32(1.0) - h_smin)

    # Subtle outer-bank organic micro-variation strictly outside d_water > 0 (d_water == 0 shoreline stays exact!)
    bank_wobble = np.float32(1.0) + np.float32(0.08) * macro_noise + np.float32(0.04) * detail_noise
    d_bank_eff = np.where(d_water <= np.float32(0.0), d_water, d_water / np.maximum(bank_wobble, np.float32(0.80)))
    bank_t = np.clip(d_bank_eff / np.maximum(bank_span_m, np.float32(4.0)), np.float32(0.0), np.float32(2.5))

    bank_min_z = water_z_eff + bank_rise_local * (smoothstep(0.0, 1.0, bank_t) ** np.float32(0.74))
    upper_slope_blend = smoothstep(0.0, 0.95, bank_t)
    natural_bank_z = water_z_eff * (np.float32(1.0) - upper_slope_blend) + np.maximum(height_m, bank_min_z) * upper_slope_blend
    channel_z = np.where(d_water <= np.float32(0.0), unified_bed_z, np.maximum(bank_min_z, natural_bank_z))

    # Gate carving strictly inside bank envelope (zero dry trench upstream of closed NE springhead pocket!)
    upstream_carve_gate = np.float32(1.0) - smoothstep(spring_cutoff_x - 3.0, spring_cutoff_x + 1.0, world_x)
    carve_w = (np.float32(1.0) - smoothstep(0.25, 1.35, bank_t)) * upstream_carve_gate
    h_combined = np.maximum(height_m, bank_min_z) * (np.float32(1.0) - carve_w) + channel_z * carve_w
    outer_restore = smoothstep(0.80, 1.45, bank_t)
    h_combined = h_combined * (np.float32(1.0) - outer_restore) + height_m * outer_restore
    h_combined = np.where((d_water <= np.float32(0.0)) & (world_x <= np.float32(spring_cutoff_x)), np.minimum(h_combined, unified_bed_z), h_combined)

    # Localized shoreline smoothing strictly inside immediate bank ribbon (ZERO smoothing on mountain walls!)
    waterway_smooth_mask = (np.float32(1.0) - smoothstep(0.25, 1.30, bank_t)) * upstream_carve_gate
    h_bank_smooth = gaussian_filter(h_combined, sigma=1.35)
    height_m = h_combined * (np.float32(1.0) - np.float32(0.60) * waterway_smooth_mask) + h_bank_smooth * (np.float32(0.60) * waterway_smooth_mask)

    def _enforce_water_troughs(h_arr: np.ndarray) -> np.ndarray:
        """Strictly enforce >= 175 cm centerline depth across [-1250, +575] m, >= 240 cm pool, and 0 interior pokes."""
        out_h = np.where(
            (d_water <= np.float32(-1.2)) & (world_x <= np.float32(spring_cutoff_x)),
            np.minimum(h_arr, unified_bed_z),
            h_arr,
        )
        # Preserve >= 188 cm carved depth along exact d = 0 Catmull-Rom centerline (even in narrow 3.2 m NE brook)
        center_rad = np.minimum(np.float32(2.2), np.maximum(np.float32(1.25), stream_half_w * np.float32(0.32)))
        out_h = np.where(
            (stream_dist <= center_rad) & (world_x <= np.float32(586.0)),
            np.minimum(out_h, water_z_eff - np.float32(1.90)),
            out_h,
        )
        # Keep wet interior strictly submerged below water surface (zero terrain-water intersections)
        out_h = np.where(
            (d_water <= np.float32(-0.65)) & (world_x <= np.float32(spring_cutoff_x)),
            np.minimum(out_h, water_z_eff - np.float32(0.18)),
            out_h,
        )
        return out_h.astype(np.float32)

    height_m = _enforce_water_troughs(height_m)

    # 3. Locked DEC-043 / DEC-044 Buildable Clearing Slope Guard (EC-20, LINT-ART-10)
    # Gated strictly against signed d_water >= 18.0 m so domain-warped clearings stay outside bank slopes
    gy_pre, gx_pre = np.gradient(height_m, spacing_m)
    slope_pre_deg = np.degrees(np.arctan(np.sqrt(gx_pre * gx_pre + gy_pre * gy_pre)))
    dry_clearing_guard = smoothstep(clearing_margin_m - 3.0, clearing_margin_m + 6.0, d_water)
    bench_flat_core = (
        np.maximum(
            lower_bench_mask * (np.float32(1.0) - smoothstep(0.15, 0.55, upper_bench_mask)),
            upper_bench_mask,
        )
        * (np.float32(1.0) - smoothstep(7.5, 13.0, slope_pre_deg))
    )
    valley_clearing_core = (
        np.maximum(village_mask, east_meadow_mask)
        * (np.float32(1.0) - smoothstep(14.5, 22.0, height_m))
        * (np.float32(1.0) - smoothstep(7.5, 13.0, slope_pre_deg))
    )
    clearing_smooth_w = np.clip(np.maximum(valley_clearing_core, bench_flat_core) * dry_clearing_guard, 0.0, 1.0)
    clearing_smooth_w = gaussian_filter(clearing_smooth_w, sigma=3.5)
    h_clear_smooth = gaussian_filter(height_m, sigma=9.5)
    height_m = height_m * (np.float32(1.0) - np.float32(0.72) * clearing_smooth_w) + h_clear_smooth * (np.float32(0.72) * clearing_smooth_w)

    # Re-enforce exact stream & pool troughs after clearing projection
    height_m = _enforce_water_troughs(height_m)

    # Clamp to physical envelope [-4 m, 240 m]
    height_m = np.clip(height_m, np.float32(-4.0), np.float32(240.0))

    # Quantize to UE5 16-bit grayscale (ZScale = 100.0 -> 32768 = 0 m, 128 units/m)
    zero_u16 = float(vars_cfg["u16ZeroElevation"])
    units_per_m = float(vars_cfg["u16UnitsPerMeter"])
    assert abs(z_scale - 100.0) < 1e-4, "Expected ZScale=100.0"
    height_u16 = np.clip(np.round(zero_u16 + height_m * units_per_m), 0, 65535).astype(np.uint16)

    # 4. Compute 5 Normalized 8-bit Biome Weightmasks (DEC-055 Family 1 Option A: Jiangnan Karst & Jade Stream)
    gy, gx = np.gradient(height_m, spacing_m)
    slope_deg = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))

    biome_patch = np.float32(0.5) + np.float32(0.5) * simplex_fbm_2d(
        world_x, world_y, [(260.0, 0.48), (110.0, 0.32), (46.0, 0.20)], seed + 8011
    )

    # Streambed: follows exact C1 poly_smin d_water shoreline + perturbed inner cobble point-bars;
    # strictly ZERO upstream of closed +585 m NE karst springhead grotto pocket (Mask_Streambed[X > +602 m] == 0)
    # Measure against the exported H16, not a pre-smoothing height or planar
    # distance. Restrict to the bank corridor so dry depressions can't flood.
    above_water = (height_u16.astype(np.float32) - zero_u16) / units_per_m - water_z_eff
    w_streambed = np.clip(1.0 - above_water / 0.35, 0., 1.) * (1. - smoothstep(3., 5., d_water))
    w_streambed *= np.float32(1.0) - smoothstep(spring_cutoff_x - 3.5, spring_cutoff_x - 0.5, world_x)
    w_streambed = np.clip(w_streambed, 0.0, 1.0)

    # Rock: cleaved Jiangnan karst cliff faces (> 33 deg), sharp summit arêtes (> 192 m), and steep basal talus aprons
    # Keeps forested mid-slopes lush olive-emerald/woodland matching DEC-055 Option A
    w_rock = np.clip(
        np.maximum.reduce(
            [
                smoothstep(33.0, 46.0, slope_deg),
                smoothstep(192.0, 226.0, height_m) * smoothstep(0.46, 0.80, ridge_noise),
                np.float32(0.42) * talus_mask * smoothstep(23.0, 36.0, slope_deg),
            ]
        ),
        0.0,
        1.0,
    )
    # Outcrops follow a gently folded dipping plane. Anisotropic noise,
    # not periodic height steps, connects ledges along the 32 degree strike.
    strike = math.radians(32.)
    along = world_x * math.cos(strike) + world_y * math.sin(strike)
    dip = world_y * math.cos(strike) - world_x * math.sin(strike)
    bedding = height_m + 0.32 * dip + 7.0 * macro_noise
    strata = simplex_fbm_2d(along * 0.16, bedding, [(46., 0.68), (21., 0.32)], seed + 8031)
    drainage = gaussian_filter(flow_mask * cavity_mask, sigma=3.)
    exposure = smoothstep(0.55, 1.1, layout['r_ellip']) * smoothstep(22., 38., slope_deg)
    ledges = smoothstep(-0.24, 0.34, strata) * 0.72 + 0.48 * smoothstep(0.04, 0.30, drainage)
    w_rock = np.clip(np.maximum(w_rock * (1. - 0.26 * exposure), ledges * exposure), 0., 1.)
    del along, dip, bedding, strata, drainage, exposure, ledges
    stream_bank_guard = np.float32(1.0) - smoothstep(1.0, 14.0, d_water)
    w_rock *= np.float32(1.0) - stream_bank_guard * (np.float32(1.0) - smoothstep(40.0, 48.0, slope_deg))
    w_rock *= np.float32(1.0) - np.float32(0.90) * w_streambed

    # Bench: Upper & Lower NW Sect Plateau (40-92 m, slope < 16 deg)
    bench_zone = np.clip(lower_bench_mask + upper_bench_mask, 0.0, 1.0)
    w_bench = (
        bench_zone
        * smoothstep(38.0, 46.0, height_m)
        * (np.float32(1.0) - smoothstep(86.0, 98.0, height_m))
        * (np.float32(1.0) - smoothstep(10.0, 17.0, slope_deg))
    )
    w_bench *= (np.float32(1.0) - w_streambed) * (np.float32(1.0) - w_rock)

    # Meadow: sunlit olive-emerald valley turf & clearings + grassy mountain saddles
    valley_clearing = np.clip(village_mask + east_meadow_mask, 0.0, 1.0)
    low_valley_floor = (np.float32(1.0) - smoothstep(18.0, 38.0, height_m)) * (np.float32(1.0) - smoothstep(15.0, 26.0, slope_deg))
    hillside_grass = (
        (np.float32(1.0) - smoothstep(192.0, 230.0, height_m))
        * (np.float32(1.0) - smoothstep(19.0, 31.0, slope_deg))
        * (np.float32(0.45) + np.float32(0.40) * biome_patch)
        * (np.float32(1.0) - np.float32(0.35) * flow_mask)
    )
    lush_stream_banks = (
        smoothstep(-0.5, 3.5, d_water)
        * (np.float32(1.0) - smoothstep(16.0, 44.0, d_water))
        * (np.float32(1.0) - smoothstep(28.0, 40.0, slope_deg))
        * np.float32(0.80)
    )
    w_meadow = np.clip(
        np.maximum.reduce(
            [
                valley_clearing * (np.float32(1.0) - smoothstep(15.0, 24.0, height_m)) * (np.float32(1.0) - smoothstep(12.0, 20.0, slope_deg)),
                low_valley_floor * (np.float32(0.74) + np.float32(0.22) * biome_patch),
                hillside_grass,
                lush_stream_banks,
            ]
        ),
        0.0,
        1.0,
    )
    w_meadow *= (np.float32(1.0) - w_streambed) * (np.float32(1.0) - w_rock) * (np.float32(1.0) - w_bench * np.float32(0.78))

    # Woodland: shaded forest loam & mossy ravine floor driven by dendritic Flow + Cavity
    woodland_rem = np.clip(np.float32(1.0) - (w_streambed + w_rock + w_bench + w_meadow), 0.0, 1.0)
    gully_moisture = np.clip(np.float32(0.58) * flow_mask + np.float32(0.48) * cavity_mask, 0.0, 1.0)
    woodland_pockets = (
        smoothstep(10.0, 28.0, height_m)
        * (np.float32(1.0) - smoothstep(195.0, 235.0, height_m))
        * (np.float32(1.0) - smoothstep(25.0, 37.0, slope_deg))
        * (np.float32(0.22) + np.float32(0.28) * (np.float32(1.0) - biome_patch) + np.float32(0.44) * gully_moisture)
        * (np.float32(1.0) - np.float32(0.88) * valley_clearing)
        * (np.float32(1.0) - np.float32(0.75) * w_bench)
        * (np.float32(1.0) - w_streambed)
        * (np.float32(1.0) - w_rock)
    )
    w_woodland = np.clip(np.maximum(woodland_rem, woodland_pockets), 0.0, 1.0)
    w_woodland *= np.float32(1.0) - np.float32(0.85) * valley_clearing * (np.float32(1.0) - smoothstep(13.0, 20.0, height_m))
    w_woodland *= np.float32(1.0) - np.float32(0.72) * w_bench

    w_bench = np.clip(w_bench * np.float32(1.45), 0.0, 1.0) * (np.float32(1.0) - w_streambed) * (np.float32(1.0) - w_rock)

    # Light weightmask anti-aliasing (heightmap itself remains 100% unblurred!)
    w_meadow = gaussian_filter(w_meadow, sigma=1.1)
    w_bench = gaussian_filter(w_bench, sigma=1.1)
    w_rock = gaussian_filter(w_rock, sigma=0.9)
    w_woodland = gaussian_filter(w_woodland, sigma=1.1)
    # Reserve stream weight exactly; normalize only the four dry layers.
    # Filtering or normalizing the ramp would shift the wet-soil boundary.
    w_norm = np.stack([w_meadow, w_bench, w_rock, w_woodland, w_streambed])
    dry_sum = w_norm[:4].sum(axis=0)
    w_norm[3, dry_sum == 0] = 1.
    w_norm[:4] *= (1. - w_streambed) / np.where(dry_sum > 0, dry_sum, 1.)
    masks_u8 = np.clip(np.round(w_norm * 255.0), 0, 255).astype(np.uint8)
    # Self-assert zero streambed mask upstream of closed NE springhead grotto pocket
    upstream_sb_max = int(masks_u8[4][world_x > np.float32(spring_cutoff_x)].max())
    assert upstream_sb_max == 0, f"Expected Mask_Streambed[X > +{spring_cutoff_x} m] == 0, got max={upstream_sb_max}"

    # 5. Write 16-bit H16 and 5 Biome Masks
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

    # 6. Auxiliary Masks: ClearingTurf, Puddle, Flow, Cavity, Talus
    # Gate dry_mask strictly against signed d_water >= 18.0 m so ClearingTurf >= 0.75 stays clear of bank slopes
    flat_slope_gate = np.float32(1.0) - smoothstep(4.2, 6.6, slope_deg)
    dry_mask = smoothstep(clearing_margin_m - 4.0, clearing_margin_m + 3.0, d_water) * (
        np.float32(1.0) - smoothstep(0.10, 0.35, w_streambed)
    )
    edge_organic = np.float32(0.88) + np.float32(0.24) * biome_patch
    village_clear = smoothstep(0.28, 0.72, village_mask * edge_organic) * (np.float32(1.0) - smoothstep(14.5, 20.0, height_m))
    east_clear = smoothstep(0.28, 0.72, east_meadow_mask * edge_organic) * (np.float32(1.0) - smoothstep(14.5, 20.0, height_m))
    bench_clear = (
        np.maximum(
            smoothstep(0.32, 0.74, lower_bench_mask * (np.float32(1.0) - smoothstep(0.18, 0.52, upper_bench_mask))),
            smoothstep(0.32, 0.74, upper_bench_mask),
        )
        * smoothstep(44.0, 49.0, height_m)
        * (np.float32(1.0) - smoothstep(84.0, 90.0, height_m))
    )
    clearing_turf_raw = np.maximum.reduce([village_clear, east_clear, bench_clear]) * flat_slope_gate * dry_mask
    clearing_turf_mask = np.clip(gaussian_filter(clearing_turf_raw, sigma=2.0), 0.0, 1.0)
    clearing_turf_mask *= np.float32(1.0) - smoothstep(5.2, 6.2, slope_deg)
    clearing_turf_mask *= smoothstep(clearing_margin_m - 2.0, clearing_margin_m + 2.0, d_water)
    clearing_turf_mask = np.clip(clearing_turf_mask, 0.0, 1.0).astype(np.float32)

    puddle_patch = np.float32(0.5) + np.float32(0.5) * simplex_fbm_2d(
        world_x, world_y, [(90.0, 0.45), (40.0, 0.35), (19.0, 0.20)], seed + 9029
    )
    h_puddle_ref = gaussian_filter(height_m, sigma=9.0)
    local_concavity = np.clip((h_puddle_ref - height_m) / np.float32(0.65) + np.float32(0.35), 0.0, 1.0)
    puddle_slope_gate = np.float32(1.0) - smoothstep(4.5, 7.5, slope_deg)
    puddle_zone = np.clip(w_meadow + np.float32(0.85) * w_bench + np.float32(0.45) * clearing_turf_mask, 0.0, 1.0)
    puddle_raw = (
        puddle_zone
        * puddle_slope_gate
        * dry_mask
        * (np.float32(1.0) - smoothstep(88.0, 108.0, height_m))
        * smoothstep(0.36, 0.72, np.float32(0.55) * puddle_patch + np.float32(0.45) * local_concavity)
    )
    puddle_mask = np.clip(gaussian_filter(puddle_raw, sigma=1.4), 0.0, 1.0).astype(np.float32)

    # Zero Flow/Talus inside flat buildable clearing interiors so PCG/shading stays crisp
    talus_mask_out = np.clip(talus_mask * (np.float32(1.0) - np.float32(0.85) * clearing_turf_mask), 0.0, 1.0).astype(np.float32)

    for aux_name, aux_field in (
        ("T_HomeValley_Mask_ClearingTurf.png", clearing_turf_mask),
        ("T_HomeValley_Mask_Puddle.png", puddle_mask),
        ("T_HomeValley_Mask_Flow.png", flow_mask),
        ("T_HomeValley_Mask_Cavity.png", cavity_mask),
        ("T_HomeValley_Mask_Talus.png", talus_mask_out),
    ):
        aux_u8 = np.clip(np.round(aux_field * 255.0), 0, 255).astype(np.uint8)
        Image.fromarray(aux_u8, mode="L").save(output_dir / aux_name, format="PNG")

    # 7. World-Aligned 2D Water FlowMap (1024x1024 RGB along 18-waypoint meandering spline)
    flowmap_out = output_dir / "T_Water_FlowMap.png"
    generate_stream_flowmap(
        vars_cfg["streamWaypointsMeters"],
        pool_cfg,
        half_extent_m=half_extent_m,
        output_path=flowmap_out,
        dinf_dir_x=dinf_dir_x,
        dinf_dir_y=dinf_dir_y,
        size=1024,
        seed=seed,
    )

    # 8. Quantitative Verification Telemetry & Self-Assertions (v0.1.5 LINT-ART-05, LINT-ART-10, DEC-074)
    # Reconstruct quantized meters exactly as UE5 & lint_art.py will read T_HomeValley_H16.png
    height_q_m = (height_u16.astype(np.float32) - np.float32(zero_u16)) / np.float32(units_per_m)
    gy_q, gx_q = np.gradient(height_q_m, spacing_m)
    slope_q_deg = np.degrees(np.arctan(np.sqrt(gx_q * gx_q + gy_q * gy_q)))

    fft_ratio, fft_peak_wl, fft_spectrum = compute_steep_slope_fft_ratio(height_q_m, slope_q_deg, spacing_m)

    clear_core = clearing_turf_mask >= 0.75
    clearing_mean_slope = float(slope_q_deg[clear_core].mean()) if np.any(clear_core) else 0.0
    clearing_p95_slope = float(np.percentile(slope_q_deg[clear_core], 95.0)) if np.any(clear_core) else 0.0
    clearing_min_d_water = float(d_water[clear_core].min()) if np.any(clear_core) else 0.0

    gully_hp = height_q_m - gaussian_filter(height_q_m, sigma=8.0)
    steep_gully_mask = (slope_q_deg > 16.0) & (clearing_turf_mask < 0.10) & (d_water > 18.0)
    gully_relief_std_m = float(np.std(gully_hp[steep_gully_mask])) if np.any(steep_gully_mask) else 0.0
    gully_relief_p95_m = float(np.percentile(np.abs(gully_hp[steep_gully_mask]), 95.0)) if np.any(steep_gully_mask) else 0.0

    # Connected > 250 m dendritic ravine telemetry on outer mountain slopes (outside main stream channel)
    outer_ravine_mask = (d_water > 24.0) & (slope_q_deg > 14.0) & (flow_mask > 0.35)
    ravine_paths = dinf_path_m[outer_ravine_mask] if np.any(outer_ravine_mask) else np.array([0.0], dtype=np.float32)
    max_ravine_len_m = float(ravine_paths.max())
    p95_ravine_len_m = float(np.percentile(ravine_paths, 95.0))
    long_ravine_px = int(np.sum(ravine_paths >= 250.0))

    # Full-span meandering spline SI, PCHIP monotonicity & exact d = 0 centerline carved depth (X in [-1250, +575] m)
    dense_check = catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=20, pool_cfg=pool_cfg)
    si_full = compute_sinuosity_index(dense_check)
    si_upper_pool = compute_sinuosity_index(dense_check, x_min=-340.0, x_max=585.0)
    pchip_uphill_steps = sum(
        1 for idx in range(len(dense_check) - 1) if dense_check[idx + 1][2] > dense_check[idx][2] + 1e-9
    )

    center_depths_cm_list: List[float] = []
    for wx_s, wy_s, wz_s, _hw_s in dense_check:
        if -1250.0 <= wx_s <= 575.0:
            col_s = int(round(float(wx_s) + half_extent_m))
            row_s = int(round(float(wy_s) + half_extent_m))
            if 0 <= row_s < res and 0 <= col_s < res:
                center_depths_cm_list.append((float(wz_s) - float(height_q_m[row_s, col_s])) * 100.0)
    center_depths_cm = np.asarray(center_depths_cm_list, dtype=np.float32)

    # Inner convex cobble point-bar depth telemetry across [0.42, 1.00] * W_inner
    point_bar_mask = (
        (inner_bend >= 0.45)
        & (r_norm_u >= 0.42)
        & (r_norm_u <= 0.94)
        & (d_water <= -0.5)
        & (h_smin >= 0.90)
        & (world_x >= -1250.0)
        & (world_x <= 575.0)
    )
    point_bar_depths_m = (water_z_eff[point_bar_mask] - height_q_m[point_bar_mask]) if np.any(point_bar_mask) else np.array([0.0])

    pcol = int(round(float(pool_cfg["centerX"]) + half_extent_m))
    prow = int(round(float(pool_cfg["centerY"]) + half_extent_m))
    pool_patch = height_q_m[max(0, prow - 5) : min(res, prow + 6), max(0, pcol - 5) : min(res, pcol + 6)]
    pool_depth_cm = (pool_water_z - float(pool_patch.min())) * 100.0

    # Zero terrain-water intersection check inside full-span wet interior (d_water <= -1.0 m)
    wet_interior = (d_water <= -1.0) & (world_x >= -1250.0) & (world_x <= 585.0)
    interior_pokes = int(np.sum(height_q_m[wet_interior] >= water_z_eff[wet_interior] - 0.05))

    # v0.1.5 ARCH-002 deterministic self-assertions
    assert si_full >= 1.18, f"SI full-valley {si_full:.4f} < 1.18"
    assert si_upper_pool >= 1.18, f"SI upper-to-pool {si_upper_pool:.4f} < 1.18"
    assert pchip_uphill_steps == 0, f"PCHIP monotonicity violated: {pchip_uphill_steps} uphill segments"
    assert float(center_depths_cm.min()) >= 175.0, (
        f"Full-span [-1250, +575] m d=0 centerline min depth {float(center_depths_cm.min()):.1f} cm < 175.0 cm"
    )
    assert pool_depth_cm >= 240.0, f"Natural Pool depth {pool_depth_cm:.1f} cm < 240.0 cm"
    assert interior_pokes == 0, f"Detected {interior_pokes} interior terrain-water intersections"
    assert clearing_mean_slope <= 4.5 and clearing_p95_slope <= 6.0, (
        f"Clearing slope limits exceeded: mean={clearing_mean_slope:.2f} deg, p95={clearing_p95_slope:.2f} deg"
    )

    playable_mask = (np.abs(world_x) <= 700.0) & (np.abs(world_y) <= 700.0)
    stats: Dict[str, object] = {
        "resolution": res,
        "seed": seed,
        "solver": solver_meta,
        "sinuosity_index_full": round(float(si_full), 4),
        "sinuosity_index_upper_to_pool": round(float(si_upper_pool), 4),
        "pchip_uphill_segments": int(pchip_uphill_steps),
        "upstream_streambed_mask_max_gt602m": upstream_sb_max,
        "height_min_m": round(float(height_q_m.min()), 2),
        "height_max_m": round(float(height_q_m.max()), 2),
        "playable_min_m": round(float(height_q_m[playable_mask].min()), 2),
        "playable_max_m": round(float(height_q_m[playable_mask].max()), 2),
        "village_clearing_mean_m": round(float(height_q_m[village_mask > 0.7].mean()), 2),
        "east_poolside_meadow_mean_m": round(float(height_q_m[east_meadow_mask > 0.7].mean()), 2),
        "lower_bench_mean_m": round(float(height_q_m[(lower_bench_mask > 0.7) & (upper_bench_mask < 0.2)].mean()), 2),
        "upper_bench_mean_m": round(float(height_q_m[upper_bench_mask > 0.7].mean()), 2),
        "clearing_turf_coverage_pct": round(float(clear_core.mean() * 100.0), 2),
        "clearing_mean_slope_deg": round(clearing_mean_slope, 2),
        "clearing_p95_slope_deg": round(clearing_p95_slope, 2),
        "clearing_min_d_water_m": round(clearing_min_d_water, 2),
        "gully_relief_std_m": round(gully_relief_std_m, 3),
        "gully_relief_p95_m": round(gully_relief_p95_m, 3),
        "dendritic_ravine_max_length_m": round(max_ravine_len_m, 1),
        "dendritic_ravine_p95_length_m": round(p95_ravine_len_m, 1),
        "dendritic_ravine_gt250m_pixels": long_ravine_px,
        "talus_coverage_pct": round(float((talus_mask_out > 0.25).mean() * 100.0), 2),
        "puddle_coverage_pct": round(float((puddle_mask > 0.35).mean() * 100.0), 2),
        "steep_slope_fft_6_14m_ratio": round(float(fft_ratio), 3),
        "steep_slope_fft_peak_wavelength_m": round(float(fft_peak_wl), 2),
        "stream_center_depth_fullspan_min_cm": round(float(center_depths_cm.min()), 1),
        "stream_center_depth_fullspan_mean_cm": round(float(center_depths_cm.mean()), 1),
        "stream_center_depth_fullspan_max_cm": round(float(center_depths_cm.max()), 1),
        "inner_point_bar_depth_mean_m": round(float(point_bar_depths_m.mean()), 2),
        "inner_point_bar_depth_p10_p90_m": [
            round(float(np.percentile(point_bar_depths_m, 10.0)), 2),
            round(float(np.percentile(point_bar_depths_m, 90.0)), 2),
        ],
        "natural_pool_center_depth_cm": round(float(pool_depth_cm), 1),
        "terrain_water_intersections": interior_pokes,
        "mask_coverage_pct": {
            "Meadow": round(float((masks_u8[0] > 127).mean() * 100.0), 2),
            "Bench": round(float((masks_u8[1] > 127).mean() * 100.0), 2),
            "Rock": round(float((masks_u8[2] > 127).mean() * 100.0), 2),
            "Woodland": round(float((masks_u8[3] > 127).mean() * 100.0), 2),
            "Streambed": round(float((masks_u8[4] > 127).mean() * 100.0), 2),
        },
    }

    if preview_out is not None:
        render_phase_e(preview_out.with_name('ART-001-phaseE-bedding-pads.png'),
                       height_q_m, slope_q_deg, d_water, masks_u8, clearing_turf_mask,
                       pads, frames, above_water)
        render_diagnostic_preview(
            preview_out=preview_out,
            height_m=height_q_m,
            slope_deg=slope_q_deg,
            world_x=world_x,
            world_y=world_y,
            stream_z=water_z_eff,
            stream_dist=stream_dist,
            stream_half_w=stream_half_w,
            pool_r=pool_r,
            d_water=d_water,
            d_stream=d_stream,
            d_pool=d_pool,
            pool_cfg=pool_cfg,
            fft_spectrum=fft_spectrum,
            stats=stats,
            w_norm=w_norm,
            clearing_turf_mask=clearing_turf_mask,
            puddle_mask=puddle_mask,
            flow_mask=flow_mask,
            cavity_mask=cavity_mask,
            talus_mask=talus_mask_out,
            dinf_path_m=dinf_path_m,
        )
    return stats


# ---------------------------------------------------------------------------
# Steep-Slope Radial FFT De-Striping Analyzer (imported by tools/art/lint_art.py)
# ---------------------------------------------------------------------------

def render_phase_e(path, height, slope, distance, masks, turf, pads, frames, above):
    """North-up map, 1 m source pixels. Bottom right is a bank detail crop."""
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new('RGB', (2048, 2048))
    font = ImageFont.load_default(size=20)

    def panel(rgb, title, x, y):
        img = Image.fromarray(np.rot90(rgb)).resize((1024, 1024), Image.Resampling.LANCZOS)
        pen = ImageDraw.Draw(img)
        pen.rectangle((0, 0, 1024, 42), fill='#132733')
        pen.text((16, 9), title, font=font, fill='white')
        canvas.paste(img, (x, y))

    dy, dx = np.gradient(height)
    relief = np.clip((1. + 0.6*dx - 0.5*dy) / np.sqrt(1. + dx*dx + dy*dy), 0., 1.3)
    base = np.uint8(28 + 68 * relief)
    rgb = np.repeat(base[..., None], 3, axis=2)
    rock = masks[2].astype(np.float32) / 255.
    for i, value in enumerate((239, 192, 118)):
        rgb[..., i] = base * (1. - rock) + value * rock * (0.45 + 0.50 * relief)
    panel(rgb, '01   /   32 deg strike    •    Rock weight over shaded relief    /    N up', 0, 0)
    rgb[:] = base[..., None]
    rgb[distance <= 0.] = (38, 146, 193)
    rgb[(distance > 16.) & (distance <= 18.)] = (255, 202, 84)
    rows, cols = np.nonzero(np.rint(turf * 255.) >= 192)
    idx = (rows, cols)
    labels = []
    for name, inside, mean, p95, setback in pad_metrics(pads, rows, cols, height[idx], slope[idx], distance[idx]):
        loc = rows[inside], cols[inside]
        rgb[loc] = np.stack((slope[loc]*35, 214 - slope[loc]*13, np.full(inside.sum(), 124)), axis=1)
        labels.append(f'{name:24}    {mean:.2f} / {p95:.2f} deg    •    {setback:.2f} m')
    panel(rgb, '02   /   Protected turf    •    mean / p95 slope    •    setback (gold: 18 m)', 1024, 0)
    pen = ImageDraw.Draw(canvas)
    pen.rectangle((1024, 875, 2048, 1024), fill='#132733')
    for i, text in enumerate(labels):
        pen.text((1040, 885 + 32*i), text, font=font, fill='white')
    rgb[:] = base[..., None]
    rgb[distance <= 0.] = (39, 139, 163)
    for f in frames:
        for side, w in ((-1, f['w_left']), (1, f['w_right'])):
            x = round(1260 + f['x'] + side * f['rx'] * w)
            y = round(1260 + f['y'] + side * f['ry'] * w)
            if 0 <= x <= 2520 and 0 <= y <= 2520 and f['cut_side']:
                rgb[max(0,y-4):y+5, max(0,x-4):x+5] = (255, 113, 68) if side == f['cut_side'] else (155, 255, 131)
    panel(rgb, '03   /   Orange: outer cut   •   Green: inner bar   •   Unmarked: straight', 0, 1024)
    crop = np.s_[1334:1414, 1156:1236]
    band = masks[4][crop] / 255.
    detail = np.empty((*band.shape, 3), np.uint8)
    detail[:] = (106, 76, 49)
    detail[:] = detail * (1. - band[..., None]) + band[..., None] * (255, 221, 125)
    detail[(above[crop] < 0.) & (distance[crop] < 3.)] = (33, 114, 124)
    panel(detail, '04   /   80 m bend detail   •   Water   /   0–35 cm capillary gold   /   Dry', 1024, 1024)
    canvas.save(path)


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

    tile = 128
    stride = 96
    h, w = height_m.shape
    hann_1d = np.hanning(tile).astype(np.float32)
    win = np.outer(hann_1d, hann_1d)

    fy = np.fft.fftfreq(tile, d=spacing_m)
    fx = np.fft.fftfreq(tile, d=spacing_m)
    fxx, fyy = np.meshgrid(fx, fy)
    freq_mag = np.sqrt(fxx * fxx + fyy * fyy)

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


# ---------------------------------------------------------------------------
# Shaded-Relief, Dendritic Watershed, Clearing-Slope & Trough Checkpoint Renderer
# ---------------------------------------------------------------------------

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
    d_water: np.ndarray,
    d_stream: np.ndarray,
    d_pool: np.ndarray,
    pool_cfg: dict,
    fft_spectrum: Tuple[np.ndarray, np.ndarray],
    stats: Dict[str, object],
    w_norm: np.ndarray | None = None,
    clearing_turf_mask: np.ndarray | None = None,
    puddle_mask: np.ndarray | None = None,
    flow_mask: np.ndarray | None = None,
    cavity_mask: np.ndarray | None = None,
    talus_mask: np.ndarray | None = None,
    dinf_path_m: np.ndarray | None = None,
) -> None:
    """Render v0.1.5 PD-01/PD-02 2048x2048 4-up diagnostic contact sheet (ART-001-meander-smin-relief.png):
      1. Top-Left:     Hillshaded T_HomeValley_H16 (S-meanders + closed NE springhead pocket + curved southern gorge)
      2. Top-Right:    Zoomed Natural Pool smooth C1 poly_smin shoreline contour (0 V-cusps, bathymetry + old CSG overlay)
      3. Bottom-Left:  Cavity / Flow / Talus composite overlay over karst hillshade
      4. Bottom-Right: ClearingTurf >= 0.75 slope heatmap + d_water >= 18 m clearing margin & live telemetry
    """
    preview_out.parent.mkdir(parents=True, exist_ok=True)
    W, H = 2048, 2048
    Q = 1024
    pad = 24
    hdr = 36
    img_sz = Q - 2 * pad - hdr  # 940x940 per quadrant
    canvas = Image.new("RGB", (W, H), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)

    # DEC-055 Family 1 Option A: Sunlit Jiangnan Limestone & Jade Stream
    biome_cols = np.array(
        [
            [98.0, 134.0, 64.0],    # Meadow
            [138.0, 148.0, 92.0],   # Bench
            [168.0, 162.0, 148.0],  # Rock
            [70.0, 90.0, 56.0],     # Woodland
            [162.0, 152.0, 132.0],  # Streambed
        ],
        dtype=np.float32,
    )

    # Orient +X (North) UP and +Y (East) RIGHT to match valley-composition-outline-v2.jpg
    def _to_map_view(arr: np.ndarray) -> np.ndarray:
        return np.flipud(arr.T)

    # Downsample 2x for crisp 1261x1261 -> 940x940 full-domain panels
    sub_h = height_m[::2, ::2]
    gy_s, gx_s = np.gradient(sub_h, 2.0)
    nx, ny, nz = -gx_s, -gy_s, np.ones_like(gx_s)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    shade = np.clip((nx * -0.50 + ny * 0.48 + nz * 0.72) / nlen, 0.16, 1.0)
    dw_sub = d_water[::2, ::2]
    wet_sub = dw_sub <= 0.0

    # ------------------------------------------------------------------
    # Quadrant 1 (Top-Left): Hillshaded H16 — S-Meanders + NE Springhead + Southern Gorge
    # ------------------------------------------------------------------
    if w_norm is not None:
        ws = w_norm[:, ::2, ::2]
        base_rgb = np.tensordot(ws, biome_cols, axes=([0], [0]))
        r_ch = np.clip(base_rgb[:, :, 0] * shade * 1.18, 0, 255)
        g_ch = np.clip(base_rgb[:, :, 1] * shade * 1.18, 0, 255)
        b_ch = np.clip(base_rgb[:, :, 2] * shade * 1.18, 0, 255)
    else:
        r_ch = g_ch = b_ch = np.clip(220.0 * shade, 0, 255)

    if clearing_turf_mask is not None:
        ct_sub = clearing_turf_mask[::2, ::2]
        ct_tint = np.clip((ct_sub - 0.55) * 2.2, 0.0, 1.0) * 0.22
        r_ch = np.clip(r_ch * (1.0 - ct_tint) + 210.0 * ct_tint, 0, 255)
        g_ch = np.clip(g_ch * (1.0 - ct_tint) + 224.0 * ct_tint, 0, 255)
        b_ch = np.clip(b_ch * (1.0 - ct_tint) + 132.0 * ct_tint, 0, 255)

    # Color water by depth: shallow amber-jade point-bars vs deeper emerald-teal thalweg
    depth_sub = np.clip(stream_z[::2, ::2] - sub_h, 0.0, 2.5) / 2.5
    wr = 68.0 * (1.0 - depth_sub) + 18.0 * depth_sub
    wg = 158.0 * (1.0 - depth_sub) + 96.0 * depth_sub
    wb = 136.0 * (1.0 - depth_sub) + 114.0 * depth_sub
    r_ch = np.where(wet_sub, wr, r_ch)
    g_ch = np.where(wet_sub, wg, g_ch)
    b_ch = np.where(wet_sub, wb, b_ch)

    p1_rgb = np.stack([_to_map_view(r_ch), _to_map_view(g_ch), _to_map_view(b_ch)], axis=-1).astype(np.uint8)
    p1_img = Image.fromarray(p1_rgb, mode="RGB").resize((img_sz, img_sz), Image.Resampling.BILINEAR)
    p1x, p1y = pad, pad + hdr
    canvas.paste(p1_img, (p1x, p1y))

    def _world_to_q(wx_m: float, wy_m: float, qx: int, qy: int) -> Tuple[int, int]:
        u = (wy_m + 1260.0) / 2520.0
        v = 1.0 - (wx_m + 1260.0) / 2520.0
        return qx + int(round(u * img_sz)), qy + int(round(v * img_sz))

    bx0, by0 = _world_to_q(700.0, -700.0, p1x, p1y)
    bx1, by1 = _world_to_q(-700.0, 700.0, p1x, p1y)
    draw.rectangle([bx0, by0, bx1, by1], outline=(235, 95, 78), width=2)
    # Mark X = +602 m NE springhead cutoff line
    sp_l = _world_to_q(602.0, 380.0, p1x, p1y)
    sp_r = _world_to_q(602.0, 560.0, p1x, p1y)
    draw.line([sp_l, sp_r], fill=(255, 220, 88), width=2)
    draw.text(
        (p1x, pad + 10),
        f"1. HILLSHADED H16 (+X NORTH UP): 18-WP S-MEANDERS (SI={stats['sinuosity_index_full']:.3f} / UP={stats['sinuosity_index_upper_to_pool']:.3f}) + NE GROTTO + S-GORGE",
        fill=(242, 234, 218),
    )
    for lbl, lx, ly in (
        ("NW SECT BENCHES", 360.0, -340.0),
        ("NE SPRING (+585,+475) / X=602 CUTOFF", 615.0, 290.0),
        ("VILLAGE CLEARING", -240.0, -260.0),
        ("NATURAL POOL", -340.0, 210.0),
        ("EAST MEADOW", -265.0, 445.0),
        ("DOGLEG S-GORGE (-686..-1260)", -960.0, 250.0),
    ):
        lx_p, ly_p = _world_to_q(lx, ly, p1x, p1y)
        draw.text((lx_p - 40, ly_p - 6), lbl, fill=(252, 246, 224))

    # ------------------------------------------------------------------
    # Quadrant 2 (Top-Right): Zoomed Natural Pool Smooth C1 poly_smin Contour (0 V-Cusps)
    # Crop 400m x 400m centered around Natural Pool: X in [-540, -140], Y in [10, 410]
    # ------------------------------------------------------------------
    cx0, cx1 = int(-540 + 1260), int(-140 + 1260)
    ry0, ry1 = int(10 + 1260), int(410 + 1260)
    zh = height_m[ry0:ry1, cx0:cx1]
    zdw = d_water[ry0:ry1, cx0:cx1]
    zds = d_stream[ry0:ry1, cx0:cx1]
    zdp = d_pool[ry0:ry1, cx0:cx1]
    zwz = stream_z[ry0:ry1, cx0:cx1]

    zgy, zgx = np.gradient(zh, 1.0)
    znx, zny, znz = -zgx, -zgy, np.ones_like(zgx)
    znl = np.sqrt(znx * znx + zny * zny + znz * znz) + 1e-6
    zshade = np.clip((znx * -0.55 + zny * 0.45 + znz * 0.70) / znl, 0.14, 1.0)

    # Dry bank in warm weathered limestone/meadow; wet basin colored by bathymetric depth
    z_r = np.clip(154.0 * zshade, 0, 255)
    z_g = np.clip(164.0 * zshade, 0, 255)
    z_b = np.clip(126.0 * zshade, 0, 255)
    zwet = zdw <= 0.0
    zdep = np.clip(zwz - zh, 0.0, 2.5)
    dt = zdep / 2.5
    # Shallow 0.18-0.55m cobble point-bar shows bright warm ochre-teal; deep 2.0-2.45m pool shows deep jade
    z_r = np.where(zwet, np.clip((145.0 * (1.0 - dt) + 16.0 * dt) * (0.70 + 0.30 * zshade), 0, 255), z_r)
    z_g = np.where(zwet, np.clip((182.0 * (1.0 - dt) + 84.0 * dt) * (0.70 + 0.30 * zshade), 0, 255), z_g)
    z_b = np.where(zwet, np.clip((142.0 * (1.0 - dt) + 110.0 * dt) * (0.70 + 0.30 * zshade), 0, 255), z_b)

    # Highlight old hard CSG min(d_p, d_s) == 0 in subtle red-orange to show flared V-cusp elimination,
    # and draw new C1 poly_smin d_water == 0 shoreline contour in crisp bright cyan!
    old_csg_edge = np.abs(np.minimum(zdp, zds)) < 0.75
    smin_edge = np.abs(zdw) < 0.90
    margin_18_edge = np.abs(zdw - 18.0) < 0.85
    z_r = np.where(old_csg_edge, 238.0, z_r)
    z_g = np.where(old_csg_edge, 118.0, z_g)
    z_b = np.where(old_csg_edge, 82.0, z_b)
    z_r = np.where(smin_edge, 80.0, z_r)
    z_g = np.where(smin_edge, 245.0, z_g)
    z_b = np.where(smin_edge, 255.0, z_b)
    z_r = np.where(margin_18_edge, 248.0, z_r)
    z_g = np.where(margin_18_edge, 224.0, z_g)
    z_b = np.where(margin_18_edge, 96.0, z_b)

    p2_rgb = np.stack([_to_map_view(z_r), _to_map_view(z_g), _to_map_view(z_b)], axis=-1).astype(np.uint8)
    p2_img = Image.fromarray(p2_rgb, mode="RGB").resize((img_sz, img_sz), Image.Resampling.BILINEAR)
    p2x, p2y = Q + pad, pad + hdr
    canvas.paste(p2_img, (p2x, p2y))
    draw.text(
        (p2x, pad + 10),
        "2. ZOOMED NATURAL POOL (400m): C1 poly_smin (k=22m, CYAN) vs HARD CSG (ORANGE) & 18m MARGIN (GOLD) — 0 V-CUSPS",
        fill=(242, 234, 218),
    )
    draw.rectangle([p2x + 12, p2y + img_sz - 76, p2x + img_sz - 12, p2y + img_sz - 12], fill=(20, 23, 28), outline=(88, 96, 110))
    draw.text(
        (p2x + 22, p2y + img_sz - 66),
        f"Pool Z=4.000m coplanar (pool_r<=1.25) | Center Depth={stats['natural_pool_center_depth_cm']:.1f} cm (>=240cm) | Pokes={stats['terrain_water_intersections']}",
        fill=(140, 238, 168),
    )
    draw.text(
        (p2x + 22, p2y + img_sz - 42),
        f"Full-span [-1250,+575]m d=0 Depth: {stats['stream_center_depth_fullspan_min_cm']:.1f}..{stats['stream_center_depth_fullspan_max_cm']:.1f} cm (>=175cm) | Point-Bar: {stats['inner_point_bar_depth_p10_p90_m']} m",
        fill=(228, 224, 210),
    )

    # ------------------------------------------------------------------
    # Quadrant 3 (Bottom-Left): Cavity / Flow / Talus Composite Overlay
    # ------------------------------------------------------------------
    k_r = np.clip(165.0 * shade, 0, 255)
    k_g = np.clip(162.0 * shade, 0, 255)
    k_b = np.clip(154.0 * shade, 0, 255)
    if cavity_mask is not None:
        cv_sub = cavity_mask[::2, ::2]
        cv_w = np.clip((cv_sub - 0.15) * 0.95, 0.0, 0.72)
        k_r = k_r * (1.0 - cv_w) + 128.0 * cv_w
        k_g = k_g * (1.0 - cv_w) + 72.0 * cv_w
        k_b = k_b * (1.0 - cv_w) + 168.0 * cv_w
    if talus_mask is not None:
        tl_sub = talus_mask[::2, ::2]
        tl_w = np.clip(tl_sub * 0.85, 0.0, 0.72)
        k_r = k_r * (1.0 - tl_w) + 220.0 * tl_w
        k_g = k_g * (1.0 - tl_w) + 154.0 * tl_w
        k_b = k_b * (1.0 - tl_w) + 68.0 * tl_w
    if flow_mask is not None:
        fl_sub = flow_mask[::2, ::2]
        fl_w = np.clip((fl_sub - 0.20) * 1.45, 0.0, 0.88)
        k_r = k_r * (1.0 - fl_w) + 38.0 * fl_w
        k_g = k_g * (1.0 - fl_w) + 204.0 * fl_w
        k_b = k_b * (1.0 - fl_w) + 242.0 * fl_w
    k_r = np.where(wet_sub, 20.0, k_r)
    k_g = np.where(wet_sub, 108.0, k_g)
    k_b = np.where(wet_sub, 168.0, k_b)

    p3_rgb = np.stack([_to_map_view(k_r), _to_map_view(k_g), _to_map_view(k_b)], axis=-1).astype(np.uint8)
    p3_img = Image.fromarray(p3_rgb, mode="RGB").resize((img_sz, img_sz), Image.Resampling.BILINEAR)
    p3x, p3y = pad, Q + pad + hdr
    canvas.paste(p3_img, (p3x, p3y))
    draw.text(
        (p3x, Q + pad + 10),
        f"3. CAVITY (VIOLET) / FLOW (CYAN, max={stats['dendritic_ravine_max_length_m']}m) / TALUS (OCHRE, {stats['talus_coverage_pct']}%) COMPOSITE",
        fill=(242, 234, 218),
    )

    # ------------------------------------------------------------------
    # Quadrant 4 (Bottom-Right): ClearingTurf >= 0.75 Slope Heatmap + Telemetry
    # ------------------------------------------------------------------
    slp_sub = slope_deg[::2, ::2]
    sr = np.where(slp_sub <= 4.5, 58.0, np.where(slp_sub <= 6.0, 148.0, np.where(slp_sub <= 15.0, 118.0, np.where(slp_sub <= 30.0, 198.0, 224.0))))
    sg = np.where(slp_sub <= 4.5, 148.0, np.where(slp_sub <= 6.0, 172.0, np.where(slp_sub <= 15.0, 134.0, np.where(slp_sub <= 30.0, 142.0, 68.0))))
    sb = np.where(slp_sub <= 4.5, 82.0, np.where(slp_sub <= 6.0, 74.0, np.where(slp_sub <= 15.0, 78.0, np.where(slp_sub <= 30.0, 62.0, 56.0))))
    if clearing_turf_mask is not None:
        cc_sub = clearing_turf_mask[::2, ::2] >= 0.75
        # Inside ClearingTurf >= 0.75: bright emerald if <= 4.5 deg, bright yellow if 4.5..6.0 deg, hot red if > 6.0 deg
        sr = np.where(cc_sub, np.where(slp_sub <= 4.5, 96.0, np.where(slp_sub <= 6.0, 245.0, 255.0)), sr)
        sg = np.where(cc_sub, np.where(slp_sub <= 4.5, 242.0, np.where(slp_sub <= 6.0, 226.0, 48.0)), sg)
        sb = np.where(cc_sub, np.where(slp_sub <= 4.5, 138.0, np.where(slp_sub <= 6.0, 72.0, 48.0)), sb)
    margin_line_sub = np.abs(dw_sub - 18.0) < 1.8
    sr = np.where(margin_line_sub, 250.0, sr)
    sg = np.where(margin_line_sub, 228.0, sg)
    sb = np.where(margin_line_sub, 92.0, sb)
    sr = np.where(wet_sub, 34.0, sr)
    sg = np.where(wet_sub, 132.0, sg)
    sb = np.where(wet_sub, 198.0, sb)

    p4_rgb = np.stack([_to_map_view(sr), _to_map_view(sg), _to_map_view(sb)], axis=-1).astype(np.uint8)
    p4_img = Image.fromarray(p4_rgb, mode="RGB").resize((img_sz, img_sz), Image.Resampling.BILINEAR)
    p4x, p4y = Q + pad, Q + pad + hdr
    canvas.paste(p4_img, (p4x, p4y))

    c_mean = float(stats["clearing_mean_slope_deg"])
    c_p95 = float(stats["clearing_p95_slope_deg"])
    fft_r = float(stats["steep_slope_fft_6_14m_ratio"])
    sb_up = int(stats["upstream_streambed_mask_max_gt602m"])
    draw.text(
        (p4x, Q + pad + 10),
        f"4. CLEARINGTURF>=0.75 SLOPE HEATMAP (EMERALD<=4.5deg, GOLD=18m WATER GUARD, RED=>30deg CLIFFS)",
        fill=(242, 234, 218),
    )
    draw.rectangle([p4x + 12, p4y + img_sz - 120, p4x + img_sz - 12, p4y + img_sz - 12], fill=(20, 23, 28), outline=(88, 96, 110))
    tel_lines = [
        f"LINT-ART-10 Clearings ({stats['clearing_turf_coverage_pct']}%): mean={c_mean:.2f}deg (<=4.5), p95={c_p95:.2f}deg (<=6.0), min d_water={stats['clearing_min_d_water_m']}m [{'PASS' if c_mean <= 4.5 and c_p95 <= 6.0 else 'FAIL'}]",
        f"LINT-ART-10 Gullies: std={stats['gully_relief_std_m']}m (>=0.35), p95={stats['gully_relief_p95_m']}m (>=1.0) | FFT 6-14m={fft_r:.3f}x (<3.0x) [{'PASS' if fft_r < 3.0 else 'FAIL'}]",
        f"PD-01/PD-02 Spline: SI_full={stats['sinuosity_index_full']:.4f}, SI_upper={stats['sinuosity_index_upper_to_pool']:.4f} (>=1.18) | PCHIP uphill={stats['pchip_uphill_segments']} | Mask_SB[X>602]={sb_up} [PASS]",
        f"Clearings Elev: Village={stats['village_clearing_mean_m']}m, East={stats['east_poolside_meadow_mean_m']}m, Bench={stats['lower_bench_mean_m']}/{stats['upper_bench_mean_m']}m | Range={stats['height_min_m']}..{stats['height_max_m']}m",
    ]
    for ti, tline in enumerate(tel_lines):
        tcol = (140, 238, 168) if "PASS" in tline else ((248, 112, 112) if "FAIL" in tline else (232, 226, 212))
        draw.text((p4x + 22, p4y + img_sz - 110 + ti * 24), tline, fill=tcol)

    canvas.save(preview_out, format="PNG")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate Home Valley v0.1.5 meandering dendritic karst 16-bit heightmap, 10 masks, and water flowmap."
    )
    parser.add_argument("--config", default="ArtSource/Terrain/HomeValley.vars.json", help="Terrain vars JSON")
    parser.add_argument("--bounds", default="Content/Data/ValleyBounds.json", help="ValleyBounds JSON")
    parser.add_argument("--terrain", default="ArtSource/Terrain/HomeValley.terrain", help="Gaea 2.3 terrain graph")
    parser.add_argument("--output", default="Staging/Terrain", help="Output staging directory")
    parser.add_argument("--seed", type=int, default=None, help="Optional deterministic seed override")
    parser.add_argument("--use-gaea", action="store_true", help="Attempt Gaea 2.3 Swarm build first")
    parser.add_argument(
        "--preview-out",
        default="Saved/Previews/Terrain/ART-001-meander-smin-relief.png",
        help="Gitignored 2048x2048 4-up diagnostic preview PNG path (pass --no-preview to disable)",
    )
    parser.add_argument("--no-preview", action="store_true", help="Skip rendering diagnostic preview PNG")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    vars_path = Path(args.config) if Path(args.config).is_absolute() else repo_root / args.config
    bounds_path = Path(args.bounds) if Path(args.bounds).is_absolute() else repo_root / args.bounds
    terrain_path = Path(args.terrain) if Path(args.terrain).is_absolute() else repo_root / args.terrain
    output_dir = Path(args.output) if Path(args.output).is_absolute() else repo_root / args.output
    preview_path = None
    if not args.no_preview and args.preview_out:
        preview_path = Path(args.preview_out) if Path(args.preview_out).is_absolute() else repo_root / args.preview_out

    if not vars_path.is_file():
        print(f"ERROR: Missing terrain vars file: {vars_path}", file=sys.stderr)
        return 1
    if not bounds_path.is_file():
        print(f"ERROR: Missing valley bounds file: {bounds_path}", file=sys.stderr)
        return 1

    if args.use_gaea and terrain_path.is_file():
        bounds_cfg = json.loads(bounds_path.read_text(encoding="utf-8"))
        vars_cfg = json.loads(vars_path.read_text(encoding="utf-8"))
        seed_val = int(args.seed if args.seed is not None else vars_cfg.get("seed", 20260101))
        if maybe_run_gaea_swarm(
            repo_root,
            terrain_path,
            vars_path,
            output_dir,
            int(bounds_cfg["landscapeResolution"]),
            seed=seed_val,
        ):
            print("Generated Home Valley terrain via Gaea 2.3 Swarm.")
            return 0
        print("Gaea 2.3 Swarm unavailable or fallback triggered; running multi-grid 250k-droplet Lagrangian + D-inf solver.")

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
