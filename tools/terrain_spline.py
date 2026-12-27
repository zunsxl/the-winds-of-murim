"""Pure-stdlib fluvial spline, PCHIP elevation, shoreline perturbation & poly_smin confluence math.

Shared verbatim across:
  - tools/terrain/generate_home_valley.py (ARCH-002)
  - tools/terrain/test_terrain_spline.py  (T-TOOL-05)
  - tools/dcc/build_water_meshes.py       (ARCH-003)
  - tools/dcc/build_all_meshes.py         (ARCH-003)
  - tools/art/lint_art.py                 (ARCH-003)
  - tools/ue_import/assemble_home_valley.py (ARCH-005)

Contract: docs/specs/v0.1.5-technical-spec.md Overview §2.1 & DEC-074.
Pure Python standard library only (zero NumPy/SciPy dependency so headless Blender and
unit tests run identically everywhere).
"""

from __future__ import annotations

import math
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

# Default Natural Pool geometry (ArtSource/Terrain/HomeValley.vars.json, DEC-074)
DEFAULT_POOL_CFG: Dict[str, float] = {
    "centerX": -340.0,
    "centerY": 210.0,
    "waterSurfaceZ": 4.0,
    "bedDepth": 2.45,
    "radiusX": 74.0,
    "radiusY": 58.0,
    "rotationDeg": -22.0,
    "meanRadiusM": 65.5,
    "confluenceSminRadiusM": 22.0,
    "levelRadiusMax": 1.25,
}

DEFAULT_KS_MIN_M: float = 22.0
DEFAULT_POOL_MEAN_RADIUS_M: float = 65.5
DEFAULT_CURVATURE_REF_RADIUS_M: float = 140.0
DEFAULT_SPRINGHEAD_X_M: float = 585.0
DEFAULT_SPRINGHEAD_Y_M: float = 475.0
DEFAULT_SPRINGHEAD_UPSTREAM_SEMI_M: float = 11.0
DEFAULT_SPRINGHEAD_LATERAL_EXTRA_M: float = 2.0
DEFAULT_PERTURB_SEED: int = 20260101


def _clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    """C1 cubic Hermite smoothstep in [0.0, 1.0]."""
    denom = edge1 - edge0
    if abs(denom) < 1e-12:
        return 1.0 if x >= edge1 else 0.0
    t = _clamp((x - edge0) / denom, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def pool_norm_radius(
    world_x: float,
    world_y: float,
    pool_cfg: Optional[Mapping[str, float]] = None,
) -> float:
    """Normalized organic radial distance r_pool from Natural Pool center (r_pool == 1.0 at shoreline)."""
    cfg = pool_cfg if pool_cfg is not None else DEFAULT_POOL_CFG
    px0 = float(cfg.get("centerX", -340.0))
    py0 = float(cfg.get("centerY", 210.0))
    prx = max(float(cfg.get("radiusX", 74.0)), 1e-3)
    pry = max(float(cfg.get("radiusY", 58.0)), 1e-3)
    pang = math.radians(float(cfg.get("rotationDeg", -22.0)))
    cp, sp = math.cos(pang), math.sin(pang)
    dx = world_x - px0
    dy = world_y - py0
    rxp = dx * cp - dy * sp
    ryp = dx * sp + dy * cp
    ang = math.atan2(ryp / pry, rxp / prx)
    wobble = 1.0 + 0.05 * math.sin(ang * 3.0 + 0.5) + 0.03 * math.cos(ang * 5.0 - 0.8)
    return math.hypot(rxp / prx, ryp / pry) / wobble


def springhead_pocket_norm_radius(
    world_x: float,
    world_y: float,
    spring_x: float = DEFAULT_SPRINGHEAD_X_M,
    spring_y: float = DEFAULT_SPRINGHEAD_Y_M,
    base_half_w: float = 3.2,
    upstream_semi_m: float = DEFAULT_SPRINGHEAD_UPSTREAM_SEMI_M,
    lateral_extra_m: float = DEFAULT_SPRINGHEAD_LATERAL_EXTRA_M,
) -> float:
    """Closed radial semi-elliptical NE springhead grotto pocket metric upstream of X = +585.0 m.

    For world_x >= spring_x, matches:
      d_spring_norm = hypot((world_x - spring_x) / 11.0, (world_y - spring_y) / (base_half_w + 2.0))
    For world_x < spring_x, closes cleanly into the stream mouth with semi-axis (base_half_w + 2.0)
    so the pocket never bleeds downstream along y == spring_y.
    """
    lat_semi = max(base_half_w + lateral_extra_m, 1.0)
    if world_x >= spring_x:
        dx_n = (world_x - spring_x) / max(upstream_semi_m, 1.0)
    else:
        dx_n = (spring_x - world_x) / lat_semi
    dy_n = (world_y - spring_y) / lat_semi
    return math.hypot(dx_n, dy_n)


def pchip_monotone_z(
    s_knots: Sequence[float],
    z_knots: Sequence[float],
    s_queries: Sequence[float],
) -> List[float]:
    """Fritsch-Carlson monotone piecewise cubic Hermite interpolation (PCHIP).

    Guarantees zero overshoot/undershoot and strict monotonicity (dZ/ds <= 0 whenever
    z_knots is non-increasing). Pure Python standard library implementation.
    """
    n = len(s_knots)
    if n != len(z_knots):
        raise ValueError(f"s_knots ({n}) and z_knots ({len(z_knots)}) must have identical length.")
    if n == 0:
        return []
    if n == 1:
        return [float(z_knots[0]) for _ in s_queries]

    sk = [float(v) for v in s_knots]
    zk = [float(v) for v in z_knots]
    h = [sk[i + 1] - sk[i] for i in range(n - 1)]
    for i, hi in enumerate(h):
        if hi <= 0.0:
            raise ValueError(f"s_knots must be strictly increasing (h[{i}] = {hi}).")
    delta = [(zk[i + 1] - zk[i]) / h[i] for i in range(n - 1)]

    if n == 2:
        d = [delta[0], delta[0]]
    else:
        d = [0.0] * n
        # Interior slopes: weighted harmonic mean (Fritsch-Butland / SciPy PCHIP)
        for i in range(1, n - 1):
            d_prev = delta[i - 1]
            d_curr = delta[i]
            if d_prev == 0.0 or d_curr == 0.0 or (d_prev > 0.0) != (d_curr > 0.0):
                d[i] = 0.0
            else:
                w1 = 2.0 * h[i] + h[i - 1]
                w2 = h[i] + 2.0 * h[i - 1]
                d[i] = (w1 + w2) / (w1 / d_prev + w2 / d_curr)

        # Endpoint slopes: shape-preserving non-centered 3-point formula clamped to [0, 3*delta]
        def _endpoint_slope(h0: float, h1: float, m0: float, m1: float) -> float:
            if m0 == 0.0:
                return 0.0
            slope = ((2.0 * h0 + h1) * m0 - h0 * m1) / (h0 + h1)
            if (slope > 0.0) != (m0 > 0.0):
                return 0.0
            max_abs = 3.0 * abs(m0)
            if abs(slope) > max_abs:
                return math.copysign(max_abs, m0)
            return slope

        d[0] = _endpoint_slope(h[0], h[1], delta[0], delta[1])
        d[-1] = _endpoint_slope(h[-1], h[-2], delta[-1], delta[-2])

    # Evaluate piecewise cubic Hermite polynomials
    out: List[float] = []
    seg = 0
    for sq_raw in s_queries:
        sq = float(sq_raw)
        if sq <= sk[0]:
            out.append(zk[0])
            continue
        if sq >= sk[-1]:
            out.append(zk[-1])
            continue
        # Binary search for interval sk[seg] <= sq <= sk[seg+1]
        if not (sk[seg] <= sq <= sk[seg + 1]):
            lo, hi_i = 0, n - 2
            while lo < hi_i:
                mid = (lo + hi_i) // 2
                if sk[mid + 1] < sq:
                    lo = mid + 1
                else:
                    hi_i = mid
            seg = lo
        hi_len = h[seg]
        t = (sq - sk[seg]) / hi_len
        t2 = t * t
        t3 = t2 * t
        h00 = 2.0 * t3 - 3.0 * t2 + 1.0
        h10 = t3 - 2.0 * t2 + t
        h01 = -2.0 * t3 + 3.0 * t2
        h11 = t3 - t2
        val = h00 * zk[seg] + h10 * hi_len * d[seg] + h01 * zk[seg + 1] + h11 * hi_len * d[seg + 1]
        out.append(val)
    return out


def compute_sinuosity_index(
    points: Sequence[Sequence[float]],
    x_min: Optional[float] = None,
    x_max: Optional[float] = None,
) -> float:
    """Compute XY arc-length sinuosity index SI = arc_length / chord_length.

    If x_min or x_max is given, filters to points with x_min <= p[0] <= x_max (inclusive).
    """
    filtered = [
        (float(p[0]), float(p[1]))
        for p in points
        if (x_min is None or float(p[0]) >= x_min) and (x_max is None or float(p[0]) <= x_max)
    ]
    if len(filtered) < 2:
        return 1.0
    arc = 0.0
    for i in range(len(filtered) - 1):
        arc += math.hypot(filtered[i + 1][0] - filtered[i][0], filtered[i + 1][1] - filtered[i][1])
    chord = math.hypot(filtered[-1][0] - filtered[0][0], filtered[-1][1] - filtered[0][1])
    if chord <= 1e-9:
        return 1.0
    return arc / chord


def _catmull_rom_planform(
    pts: Sequence[Sequence[float]],
    samples_per_seg: int,
) -> Tuple[List[Tuple[float, float, float]], List[float], List[int]]:
    """Sample a Catmull-Rom cubic through two or more (x, y, z, half_width) knots.

    Returns the (x, y, half_width) samples, their unleveled Catmull-Rom z values, and
    the sample index of each knot.
    """
    n = len(pts)
    xyw_samples: List[Tuple[float, float, float]] = []
    cr_z_samples: List[float] = []
    knot_sample_indices: List[int] = [0]

    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        count = samples_per_seg + (1 if i == n - 2 else 0)
        for s_idx in range(count):
            t = s_idx / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            vals = []
            for k in range(4):
                v = 0.5 * (
                    2.0 * p1[k]
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                vals.append(v)
            xyw_samples.append((vals[0], vals[1], vals[3]))
            cr_z_samples.append(vals[2])
        knot_sample_indices.append(len(xyw_samples) - (1 if i == n - 2 else 0))
    return xyw_samples, cr_z_samples, knot_sample_indices


def _level_z_across_pool(
    xyw_samples: Sequence[Tuple[float, float, float]],
    z_samples: List[float],
    z_knots: Sequence[float],
    pool_cfg: Mapping[str, float],
) -> List[float]:
    """Level z_samples to exact pool waterSurfaceZ across pool_r <= levelRadiusMax (1.25).

    Returns z_samples unchanged when the spline never enters the pool basin.
    """
    pool_z = float(pool_cfg.get("waterSurfaceZ", 4.0))
    level_r_in = float(pool_cfg.get("levelRadiusMax", 1.25))
    level_r_out = level_r_in + 0.30  # smooth 1.25 -> 1.55 transition

    pool_radii = [pool_norm_radius(x, y, pool_cfg) for x, y, _w in xyw_samples]
    pool_indices = [idx for idx, pr in enumerate(pool_radii) if pr <= level_r_in]
    if not pool_indices:
        return z_samples

    z_leveled: List[float] = []
    for z_val, pr in zip(z_samples, pool_radii):
        lvl_w = 1.0 - smoothstep(level_r_in, level_r_out, pr)
        z_leveled.append(z_val * (1.0 - lvl_w) + pool_z * lvl_w)

    # Enforce strict non-increasing Z(s) if waypoints are descending (eliminates any tiny wobble reversal)
    is_descending = all(z_knots[i + 1] <= z_knots[i] + 1e-12 for i in range(len(z_knots) - 1))
    if not is_descending:
        return z_leveled

    # Pool plateau span: exact pool_z is preserved on pool_r <= level_r_in
    p_first, p_last = pool_indices[0], pool_indices[-1]
    for idx in range(p_first, p_last + 1):
        z_leveled[idx] = pool_z
    # Upstream of pool: clamp >= pool_z and monotonically non-increasing approaching p_first
    for idx in range(p_first - 1, -1, -1):
        z_leveled[idx] = max(z_leveled[idx], z_leveled[idx + 1])
    # Downstream of pool: clamp <= pool_z and monotonically non-increasing leaving p_last
    for idx in range(p_last + 1, len(z_leveled)):
        z_leveled[idx] = min(z_leveled[idx], z_leveled[idx - 1])
    return z_leveled


def catmull_rom_samples(
    waypoints: Sequence[Sequence[float]],
    samples_per_seg: int = 18,
    pool_cfg: Optional[Mapping[str, float]] = None,
    monotone_z: bool = True,
) -> List[Tuple[float, float, float, float]]:
    """Evaluate a 4-component (x, y, z, half_width) fluvial spline along waypoints.

    Planform (x, y, half_width) uses Catmull-Rom cubic interpolation; water surface
    elevation z(s) uses Fritsch-Carlson monotone PCHIP over cumulative XY arc-length s
    (strictly dZ/ds <= 0 for descending waypoints) with smooth coplanar leveling to
    pool_cfg['waterSurfaceZ'] (4.000 m) across pool_r <= 1.25 when pool_cfg is supplied
    (or when monotone_z=True and default Natural Pool elevation matches a 4.00 m basin).
    """
    pts = [tuple(float(v) for v in w) for w in waypoints]
    n = len(pts)
    if n == 0:
        return []
    if n == 1:
        return [(pts[0][0], pts[0][1], pts[0][2], pts[0][3])]

    xyw_samples, cr_z_samples, knot_sample_indices = _catmull_rom_planform(pts, samples_per_seg)

    if not monotone_z:
        return [
            (xyw_samples[i][0], xyw_samples[i][1], cr_z_samples[i], xyw_samples[i][2])
            for i in range(len(xyw_samples))
        ]

    # Cumulative XY arc-length along dense Catmull-Rom planform
    cum_s: List[float] = [0.0]
    for i in range(1, len(xyw_samples)):
        ds = math.hypot(
            xyw_samples[i][0] - xyw_samples[i - 1][0],
            xyw_samples[i][1] - xyw_samples[i - 1][1],
        )
        cum_s.append(cum_s[-1] + max(ds, 1e-6))

    s_knots = [cum_s[idx] for idx in knot_sample_indices]
    z_knots = [p[2] for p in pts]
    z_pchip = pchip_monotone_z(s_knots, z_knots, cum_s)

    active_pool = pool_cfg if pool_cfg is not None else DEFAULT_POOL_CFG
    z_final = _level_z_across_pool(xyw_samples, z_pchip, z_knots, active_pool)

    return [
        (xyw_samples[i][0], xyw_samples[i][1], z_final[i], xyw_samples[i][2])
        for i in range(len(xyw_samples))
    ]


def shoreline_width_modulation(s_m: float, seed: int = DEFAULT_PERTURB_SEED) -> float:
    """Deterministic multi-octave wet-waterline width modulation delta_w(s) in approx [-0.28, +0.28].

    Matches docs/specs/v0.1.5-technical-spec.md Overview §2.1(3) verbatim for default seed=20260101.
    """
    seed_phase = 0.0 if seed == DEFAULT_PERTURB_SEED else ((seed * 2654435761) & 0xFFFF) * (2.0 * math.pi / 65536.0)
    return (
        0.14 * math.sin(0.041 * s_m + 0.7 + seed_phase)
        + 0.09 * math.sin(0.097 * s_m + 2.1 + 1.37 * seed_phase)
        + 0.05 * math.cos(0.183 * s_m - 1.3 + 0.73 * seed_phase)
    )


def evaluate_perturbed_channel(
    waypoints: Sequence[Sequence[float]],
    samples_per_seg: int = 18,
    pool_cfg: Optional[Mapping[str, float]] = None,
    seed: int = DEFAULT_PERTURB_SEED,
    r_ref_m: float = DEFAULT_CURVATURE_REF_RADIUS_M,
) -> List[Dict[str, float]]:
    """Evaluate dense meandering channel samples with PCHIP Z(s), signed curvature, and asymmetric wet widths.

    Returns a list of dicts per sample with keys:
      - x, y, z, base_half_w: Catmull-Rom planform + Fritsch-Carlson PCHIP water surface Z(s)
      - s: cumulative XY arc-length in meters from NE springhead (s[0] == 0.0)
      - tx, ty: unit downstream tangent vector
      - rx, ry: unit lateral right vector (-ty, tx) matching build_water_meshes.py
      - kappa: signed XY curvature (1/m); > 0 curves toward R=(-ty, tx), < 0 curves toward L=(ty, -tx)
      - kappa_norm: clamp(r_ref_m * kappa, -1.0, +1.0)
      - delta_w_left, delta_w_right: multi-octave wet-waterline perturbation terms
      - w_left, w_right: perturbed wet half-widths W_L(s), W_R(s) at d_norm == 1.0
    """
    dense = catmull_rom_samples(
        waypoints,
        samples_per_seg=samples_per_seg,
        pool_cfg=pool_cfg,
        monotone_z=True,
    )
    m = len(dense)
    if m == 0:
        return []

    # Cumulative arc-length s
    s_vals: List[float] = [0.0]
    for i in range(1, m):
        ds = math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1])
        s_vals.append(s_vals[-1] + max(ds, 1e-6))

    # Unit tangents via central differences
    tangents: List[Tuple[float, float]] = []
    for i in range(m):
        i0 = max(0, i - 1)
        i1 = min(m - 1, i + 1)
        tx = dense[i1][0] - dense[i0][0]
        ty = dense[i1][1] - dense[i0][1]
        tlen = math.hypot(tx, ty)
        if tlen <= 1e-9:
            tangents.append((-1.0, 0.0))
        else:
            tangents.append((tx / tlen, ty / tlen))

    # Signed curvature kappa_xy = (T_x * dT_y/ds - T_y * dT_x/ds) using smoothed window for noise-free bends
    # Half-window of ~3 samples (~15-20 m) avoids finite-difference spikes at Catmull-Rom knots
    half_win = max(1, min(3, m // 8))
    kappas: List[float] = []
    for i in range(m):
        i0 = max(0, i - half_win)
        i1 = min(m - 1, i + half_win)
        ds = max(s_vals[i1] - s_vals[i0], 1e-4)
        dtx = (tangents[i1][0] - tangents[i0][0]) / ds
        dty = (tangents[i1][1] - tangents[i0][1]) / ds
        tx, ty = tangents[i]
        kappa = tx * dty - ty * dtx
        kappas.append(kappa)

    out: List[Dict[str, float]] = []
    for i in range(m):
        wx, wy, wz, w_base = dense[i]
        s_m = s_vals[i]
        tx, ty = tangents[i]
        rx, ry = -ty, tx
        kappa = kappas[i]
        kappa_norm = _clamp(r_ref_m * kappa, -1.0, 1.0)
        dw_l = shoreline_width_modulation(s_m, seed=seed)
        dw_r = shoreline_width_modulation(s_m * 1.03 + 17.0, seed=seed)
        w_left = w_base * (1.0 + dw_l + 0.16 * max(0.0, -kappa_norm))
        w_right = w_base * (1.0 + dw_r + 0.16 * max(0.0, kappa_norm))
        out.append(
            {
                "x": wx,
                "y": wy,
                "z": wz,
                "base_half_w": w_base,
                "s": s_m,
                "tx": tx,
                "ty": ty,
                "rx": rx,
                "ry": ry,
                "kappa": kappa,
                "kappa_norm": kappa_norm,
                "delta_w_left": dw_l,
                "delta_w_right": dw_r,
                "w_left": w_left,
                "w_right": w_right,
            }
        )
    return out


BANK_KAPPA_THRESHOLD = 0.0045
BANK_SAMPLES_PER_SEG = 28


def classify_bank_curvature_frames(
    channel_samples: Sequence[Mapping[str, float]], kappa_cut_thresh: float = BANK_KAPPA_THRESHOLD,
) -> List[dict]:
    """Annotate evaluate_perturbed_channel stations without mutating the shared plan.

    R=(-ty,tx); dot(dT/ds,R)>0 makes R the *inside*. Shelf coordinates
    are (metres inward from the submerged shoulder, depth in metres).
    The slope is the nominal dry-bank rise/run angle before terrain blending.
    """
    if not math.isfinite(kappa_cut_thresh) or kappa_cut_thresh <= 0:
        raise ValueError("Expected a finite positive curvature threshold")
    frames = []
    for station in channel_samples:
        k = station["kappa"]
        cut = -1 if k >= kappa_cut_thresh else 1 if k <= -kappa_cut_thresh else 0
        outer = station["w_left" if cut < 0 else "w_right"]
        inner = station["w_right" if cut < 0 else "w_left"]
        width = _clamp(0.58 * inner - 0.65, 2.5, 6.5) if cut else 0.0
        profile = ((0.0, 0.18), (width, 0.55)) if cut else ()
        rise = 1.95 + 0.40 * abs(station["kappa_norm"]) if cut else 1.95
        slope = math.degrees(math.atan2(rise, _clamp(0.85 * outer, 5.5, 16.0)))
        frames.append(dict(station, cut_side=cut, point_bar_side=-cut, shelf_width_m=width,
                           shelf_profile_m=profile, outer_slope_deg=slope))
    return frames


def poly_smin(d_p: float, d_s: float, k_smin: float = DEFAULT_KS_MIN_M) -> float:
    """C1-continuous quadratic polynomial smooth-minimum over signed distances (k_smin = 22.0 m).

    Formula (docs/specs/v0.1.5-technical-spec.md Overview §2.1(4)):
      h = clamp(0.5 + (d_p - d_s) / (2 * k_smin), 0.0, 1.0)
      d_water = lerp(d_p, d_s, h) - k_smin * h * (1.0 - h)
    """
    if k_smin <= 0.0:
        return d_p if d_p <= d_s else d_s
    h = _clamp(0.5 + (d_p - d_s) / (2.0 * k_smin), 0.0, 1.0)
    return d_p * (1.0 - h) + d_s * h - k_smin * h * (1.0 - h)


def poly_smin_with_blend(d_p: float, d_s: float, k_smin: float = DEFAULT_KS_MIN_M) -> Tuple[float, float]:
    """Return (d_water, h) where h in [0, 1] blends pool (0) to stream (1)."""
    if k_smin <= 0.0:
        return (d_p, 0.0) if d_p <= d_s else (d_s, 1.0)
    h = _clamp(0.5 + (d_p - d_s) / (2.0 * k_smin), 0.0, 1.0)
    d_water = d_p * (1.0 - h) + d_s * h - k_smin * h * (1.0 - h)
    return d_water, h


def evaluate_pool_confluence_sdf(
    world_x: float,
    world_y: float,
    channel_samples: Sequence[Mapping[str, float]],
    pool_cfg: Optional[Mapping[str, float]] = None,
    k_smin: float = DEFAULT_KS_MIN_M,
    springhead_pocket: bool = True,
) -> Dict[str, float]:
    """Evaluate C1 poly_smin water confluence signed distance at scalar point (world_x, world_y).

    Returns dict with:
      - d_water: signed distance (m) to unified C1 wet shoreline (< 0 wet, 0 shoreline, > 0 dry)
      - d_stream: signed distance (m) to perturbed stream shoreline (d_center - W_eff)
      - d_pool: signed distance (m) to Natural Pool shoreline ((pool_r - 1.0) * R_mean)
      - h_blend: poly_smin blend factor in [0, 1] (0 = pool, 1 = stream)
      - stream_dist: Euclidean distance (m) to stream centerline
      - signed_lat: signed lateral offset (m) along R = (-ty, tx)
      - w_eff: effective perturbed half-width on this side of centerline
      - d_norm: stream_dist / w_eff
      - pool_r: normalized Natural Pool radius
      - water_z: PCHIP-monotone, pool-leveled water surface Z (m)
      - kappa_norm: normalized curvature at closest centerline point
      - s: arc-length (m) at closest centerline point
    """
    cfg = pool_cfg if pool_cfg is not None else DEFAULT_POOL_CFG
    mean_r = float(cfg.get("meanRadiusM", DEFAULT_POOL_MEAN_RADIUS_M))
    pool_z = float(cfg.get("waterSurfaceZ", 4.0))
    level_r_in = float(cfg.get("levelRadiusMax", 1.25))

    best_d2 = 1e18
    best_proj = 0.0
    best_i = 0
    best_dx = 0.0
    best_dy = 0.0

    n = len(channel_samples)
    for i in range(n - 1):
        a = channel_samples[i]
        b = channel_samples[i + 1]
        ax, ay = a["x"], a["y"]
        vx = b["x"] - ax
        vy = b["y"] - ay
        seg2 = vx * vx + vy * vy + 1e-9
        proj = _clamp(((world_x - ax) * vx + (world_y - ay) * vy) / seg2, 0.0, 1.0)
        cx = ax + proj * vx
        cy = ay + proj * vy
        dx = world_x - cx
        dy = world_y - cy
        d2 = dx * dx + dy * dy
        if d2 < best_d2:
            best_d2 = d2
            best_proj = proj
            best_i = i
            best_dx = dx
            best_dy = dy

    a = channel_samples[best_i]
    b = channel_samples[min(best_i + 1, n - 1)]
    t = best_proj
    stream_dist = math.sqrt(best_d2)
    rx = a["rx"] * (1.0 - t) + b["rx"] * t
    ry = a["ry"] * (1.0 - t) + b["ry"] * t
    rlen = math.hypot(rx, ry)
    if rlen > 1e-9:
        rx /= rlen
        ry /= rlen
    signed_lat = best_dx * rx + best_dy * ry
    w_left = a["w_left"] * (1.0 - t) + b["w_left"] * t
    w_right = a["w_right"] * (1.0 - t) + b["w_right"] * t
    w_eff = max(w_right if signed_lat >= 0.0 else w_left, 1.0)
    kappa_norm = a["kappa_norm"] * (1.0 - t) + b["kappa_norm"] * t
    s_closest = a["s"] * (1.0 - t) + b["s"] * t
    stream_z = a["z"] * (1.0 - t) + b["z"] * t

    d_s = stream_dist - w_eff
    d_norm = stream_dist / w_eff

    # Closed 14.0 m semi-elliptical NE springhead grotto pocket upstream of waypoint 0
    if springhead_pocket and n > 0:
        sx0 = channel_samples[0]["x"]
        sy0 = channel_samples[0]["y"]
        w0 = channel_samples[0]["base_half_w"]
        d_sp_norm = springhead_pocket_norm_radius(world_x, world_y, sx0, sy0, w0)
        euclid_sp = math.hypot(world_x - sx0, world_y - sy0)
        r_scale = (euclid_sp / d_sp_norm) if d_sp_norm > 1e-6 else (w0 + DEFAULT_SPRINGHEAD_LATERAL_EXTRA_M)
        d_sp_signed = (d_sp_norm - 1.0) * r_scale
        if world_x >= sx0 - 6.0 and abs(world_y - sy0) <= 30.0:
            # Smooth union between brook mouth and closed grotto pocket
            d_s = poly_smin(d_s, d_sp_signed, k_smin=2.5)
            d_norm = min(d_norm, d_sp_norm)

    pr = pool_norm_radius(world_x, world_y, cfg)
    d_p = (pr - 1.0) * mean_r
    d_water, h_blend = poly_smin_with_blend(d_p, d_s, k_smin=k_smin)

    pool_lvl_w = 1.0 - smoothstep(level_r_in, level_r_in + 0.30, pr)
    water_z = stream_z * (1.0 - pool_lvl_w) + pool_z * pool_lvl_w

    return {
        "d_water": d_water,
        "d_stream": d_s,
        "d_pool": d_p,
        "h_blend": h_blend,
        "stream_dist": stream_dist,
        "signed_lat": signed_lat,
        "w_eff": w_eff,
        "d_norm": d_norm,
        "pool_r": pr,
        "water_z": water_z,
        "kappa_norm": kappa_norm,
        "s": s_closest,
    }
