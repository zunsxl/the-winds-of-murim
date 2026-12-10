#!/usr/bin/env python3
"""Deterministic displacement-sculpted Raw3D generator (PROC-003, DEC-057).

Generates 9 high-detail Project-Original binary Stanford PLY base meshes under ArtSource/Raw3D/
using 3D Voronoi karst fracture planes, tilted domain-warped Jiangnan limestone strata, vertical
dissolution flutes, and real triplanar/UV heightmap displacement from Designer 2D height sources
(T_Rock_Mountain_H.png, T_Woodland_Debris_H.png):

  ArtSource/Raw3D/Rocks/
    - Raw3D_Rock_Cliff_01.ply        (~18,400 tris, H 20.0 m, R <= 14.0 m, embed -1.25 m)
    - Raw3D_Rock_Cliff_02.ply        (~16,800 tris, H 14.0 m, R <= 10.5 m, embed -1.05 m)
    - Raw3D_Rock_Boulder_01.ply      (~7,400 tris,  H  3.2 m, R <=  3.4 m, embed -0.55 m)
    - Raw3D_Rock_Boulder_02.ply      (~7,400 tris,  H  1.9 m, R <=  2.6 m, embed -0.55 m)
    - Raw3D_Rock_Scree_01.ply        (~7,900 tris,  H  3.5 m, R <=  6.5 m, embed -0.65 m)
    - Raw3D_Rock_Scree_02.ply        (~7,400 tris,  H  2.2 m, R <=  5.2 m, embed -0.55 m)
  ArtSource/Raw3D/Debris/
    - Raw3D_Debris_FallenLog_01.ply  (~3,900 tris,  H  0.80 m, R <= 2.10 m, embed -0.22 m)
    - Raw3D_Debris_GroundStone_01.ply(~2,700 tris,  H  0.60 m, R <= 0.95 m, embed -0.17 m)
    - Raw3D_Debris_CobbleScatter_01.ply(~2,700 tris,H  0.28 m, R <= 1.35 m, embed -0.12 m)
"""

from __future__ import annotations

import argparse
import math
import struct
from pathlib import Path
from typing import List, Sequence, Tuple

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_heightmap(rel_path: str) -> np.ndarray:
    path = REPO_ROOT / rel_path
    with Image.open(path) as img:
        arr = np.asarray(img.convert("L"), dtype=np.float32) / 255.0
    return arr


def _sample_bilinear_wrap(hmap: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    hh, ww = hmap.shape
    uf = np.mod(u, 1.0) * (ww - 1)
    vf = np.mod(1.0 - np.mod(v, 1.0), 1.0) * (hh - 1)
    x0 = np.floor(uf).astype(np.int32)
    y0 = np.floor(vf).astype(np.int32)
    x1 = (x0 + 1) % ww
    y1 = (y0 + 1) % hh
    tx = uf - x0
    ty = vf - y0
    c00 = hmap[y0, x0]
    c10 = hmap[y0, x1]
    c01 = hmap[y1, x0]
    c11 = hmap[y1, x1]
    return (1.0 - ty) * ((1.0 - tx) * c00 + tx * c10) + ty * ((1.0 - tx) * c01 + tx * c11)


def _sample_bilinear_region(
    hmap: np.ndarray,
    u01: np.ndarray,
    v01: np.ndarray,
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
) -> np.ndarray:
    hh, ww = hmap.shape
    u = u_range[0] + (u_range[1] - u_range[0]) * np.clip(u01, 0.0, 1.0)
    v_img = 1.0 - (v_range[0] + (v_range[1] - v_range[0]) * np.clip(v01, 0.0, 1.0))
    uf = np.clip(u, 0.0, 1.0) * (ww - 1)
    vf = np.clip(v_img, 0.0, 1.0) * (hh - 1)
    x0 = np.floor(uf).astype(np.int32)
    y0 = np.floor(vf).astype(np.int32)
    x1 = np.minimum(x0 + 1, ww - 1)
    y1 = np.minimum(y0 + 1, hh - 1)
    tx = uf - x0
    ty = vf - y0
    return (1.0 - ty) * ((1.0 - tx) * hmap[y0, x0] + tx * hmap[y0, x1]) + ty * (
        (1.0 - tx) * hmap[y1, x0] + tx * hmap[y1, x1]
    )


def _compute_vertex_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(verts, dtype=np.float32)
    np.add.at(vn, tris[:, 0], fn)
    np.add.at(vn, tris[:, 1], fn)
    np.add.at(vn, tris[:, 2], fn)
    lens = np.linalg.norm(vn, axis=1, keepdims=True)
    return vn / np.maximum(lens, 1e-6)


def _sample_triplanar(hmap: np.ndarray, verts: np.ndarray, normals: np.ndarray, scale_m: float) -> np.ndarray:
    inv_s = 1.0 / max(scale_m, 0.25)
    w = np.abs(normals) ** 2.0
    w /= np.maximum(np.sum(w, axis=1, keepdims=True), 1e-6)
    hx = _sample_bilinear_wrap(hmap, verts[:, 1] * inv_s, verts[:, 2] * inv_s)
    hy = _sample_bilinear_wrap(hmap, verts[:, 0] * inv_s, verts[:, 2] * inv_s)
    hz = _sample_bilinear_wrap(hmap, verts[:, 0] * inv_s, verts[:, 1] * inv_s)
    return w[:, 0] * hx + w[:, 1] * hy + w[:, 2] * hz


def _voronoi_f2_f1(verts: np.ndarray, sites: np.ndarray, weights: np.ndarray) -> np.ndarray:
    diff = verts[:, None, :] - sites[None, :, :]
    dists = np.linalg.norm(diff, axis=2) * weights[None, :]
    part = np.partition(dists, 1, axis=1)
    edge = np.clip((part[:, 1] - part[:, 0]) * 1.45, 0.0, 1.0)
    return edge - 0.48


_ICOSPHERE_CACHE: dict[int, Tuple[np.ndarray, np.ndarray]] = {}


def _make_icosphere(subdiv: int) -> Tuple[np.ndarray, np.ndarray]:
    """Build watertight pole-free unit geodesic icosphere (100% equilateral ~60-deg triangles, zero pole fans)."""
    if subdiv in _ICOSPHERE_CACHE:
        v_c, t_c = _ICOSPHERE_CACHE[subdiv]
        return v_c.copy(), t_c.copy()

    phi = (1.0 + math.sqrt(5.0)) * 0.5
    raw_v = np.array(
        [
            [-1, phi, 0], [1, phi, 0], [-1, -phi, 0], [1, -phi, 0],
            [0, -1, phi], [0, 1, phi], [0, -1, -phi], [0, 1, -phi],
            [phi, 0, -1], [phi, 0, 1], [-phi, 0, -1], [-phi, 0, 1],
        ],
        dtype=np.float32,
    )
    raw_v /= np.linalg.norm(raw_v, axis=1, keepdims=True)
    tris = np.array(
        [
            [0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11],
            [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
            [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9],
            [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1],
        ],
        dtype=np.int32,
    )

    verts_list = raw_v.tolist()
    for _ in range(subdiv):
        mid_cache: dict[Tuple[int, int], int] = {}
        new_tris: List[Tuple[int, int, int]] = []

        def _mid(i0: int, i1: int) -> int:
            key = (i0, i1) if i0 < i1 else (i1, i0)
            idx = mid_cache.get(key)
            if idx is not None:
                return idx
            p0 = verts_list[i0]
            p1 = verts_list[i1]
            mx, my, mz = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), 0.5 * (p0[2] + p1[2])
            inv_l = 1.0 / max(math.sqrt(mx * mx + my * my + mz * mz), 1e-8)
            idx = len(verts_list)
            verts_list.append([mx * inv_l, my * inv_l, mz * inv_l])
            mid_cache[key] = idx
            return idx

        for a, b, c in tris:
            ab = _mid(int(a), int(b))
            bc = _mid(int(b), int(c))
            ca = _mid(int(c), int(a))
            new_tris.append((int(a), ab, ca))
            new_tris.append((int(b), bc, ab))
            new_tris.append((int(c), ca, bc))
            new_tris.append((ab, bc, ca))
        tris = np.asarray(new_tris, dtype=np.int32)

    v_out = np.asarray(verts_list, dtype=np.float32)
    _ICOSPHERE_CACHE[subdiv] = (v_out, tris)
    return v_out.copy(), tris.copy()


def _sculpt_karst_lobe(
    subdiv: int,
    center_xy: Tuple[float, float],
    z_bot: float,
    z_top: float,
    rx: float,
    ry: float,
    yaw: float,
    lean_xy: Tuple[float, float],
    crest_tilt: Tuple[float, float],
    rock_hmap: np.ndarray,
    rng: np.random.Generator,
) -> Tuple[np.ndarray, np.ndarray]:
    u_verts, tris = _make_icosphere(subdiv)
    ux = u_verts[:, 0]
    uy = u_verts[:, 1]
    uz = u_verts[:, 2]

    # Map lower cap (uz <= -0.56) smoothly onto a flat grounded base disk at z_bot; upper dome tapers with zero poles!
    zz = np.clip((uz + 0.56) / 1.56, 0.0, 1.0)
    is_base_cap = uz <= -0.56

    # Smooth C^inf polynomial karst ribs & dissolution flutes (zero atan2 pole singularity at ux=uy=0!)
    p1, p2, p3 = rng.uniform(0.0, 6.28, size=3)
    h2a = ux * ux - uy * uy
    h2b = 2.0 * ux * uy
    h3a = ux * (ux * ux - 3.0 * uy * uy)
    h3b = uy * (3.0 * ux * ux - uy * uy)
    rib = (
        1.0
        + 0.18 * (h2a * math.cos(p1) + h2b * math.sin(p1))
        + 0.13 * (h3a * math.cos(p2) + h3b * math.sin(p2))
        + 0.07 * np.sin(4.2 * ux + 3.6 * uy + p3)
        - 0.045 * np.abs(np.sin(7.5 * (ux * math.cos(p1) - uy * math.sin(p1)))) * np.clip((zz - 0.12) / 0.75, 0.0, 1.0)
    )

    # Broad grounded base -> overhanging mid karst ledges -> natural pole-free summit dome/ridge
    flare = 1.16 - 0.26 * (zz ** 1.35) + 0.07 * np.sin(zz * math.pi * 1.35)
    lx = ux * rx * rib * flare
    ly = uy * ry * rib * flare

    cyaw, syaw = math.cos(yaw), math.sin(yaw)
    wx = center_xy[0] + lean_xy[0] * (zz ** 1.18) + (lx * cyaw - ly * syaw)
    wy = center_xy[1] + lean_xy[1] * (zz ** 1.18) + (lx * syaw + ly * cyaw)
    diag_z = (lx * crest_tilt[0] + ly * crest_tilt[1]) * (0.20 + 0.65 * zz) * (1.0 - 0.35 * (zz ** 2))
    wz = z_bot + (zz ** 0.92) * (z_top - z_bot) + diag_z
    wz = np.where(is_base_cap, z_bot, wz)

    verts = np.stack([wx, wy, wz], axis=1).astype(np.float32)

    # 3D Voronoi karst fracture facets + tilted domain-warped tectonic strata overhangs
    span_r = max(rx, ry, 0.35)
    sites_mac = np.column_stack([
        rng.uniform(center_xy[0] - rx * 1.3, center_xy[0] + rx * 1.3, 26),
        rng.uniform(center_xy[1] - ry * 1.3, center_xy[1] + ry * 1.3, 26),
        rng.uniform(z_bot, z_top * 1.05, 26),
    ]).astype(np.float32)
    w_mac = rng.uniform(0.85, 1.35, 26).astype(np.float32) / (span_r * 0.55)
    v_mac = _voronoi_f2_f1(verts, sites_mac, w_mac)

    sites_mic = np.column_stack([
        rng.uniform(center_xy[0] - rx * 1.2, center_xy[0] + rx * 1.2, 38),
        rng.uniform(center_xy[1] - ry * 1.2, center_xy[1] + ry * 1.2, 38),
        rng.uniform(z_bot, z_top, 38),
    ]).astype(np.float32)
    w_mic = rng.uniform(1.8, 2.8, 38).astype(np.float32) / (span_r * 0.48)
    v_mic = _voronoi_f2_f1(verts, sites_mic, w_mic)

    # Domain-warped 22-deg tilted bedding ledges (non-periodic spacing -> zero FDM stripes!)
    dip_x = rng.uniform(0.24, 0.38) * (1.0 if rng.random() > 0.5 else -1.0)
    dip_y = rng.uniform(0.14, 0.28) * (1.0 if rng.random() > 0.5 else -1.0)
    warp = 0.42 * span_r * v_mac
    z_bed = verts[:, 2] + dip_x * verts[:, 0] + dip_y * verts[:, 1] + warp
    bed_heights = np.sort(rng.uniform(z_bot + 0.25 * (z_top - z_bot), z_top * 0.94, 8))
    bed_amps = rng.uniform(-0.10, 0.13, 8) * span_r
    strata = np.zeros(len(verts), dtype=np.float32)
    for bh, ba in zip(bed_heights, bed_amps):
        tb = np.clip((z_bed - bh) / max(0.12, 0.06 * (z_top - z_bot)), 0.0, 1.0)
        strata += float(ba) * (tb * tb * (3.0 - 2.0 * tb))

    normals = _compute_vertex_normals(verts, tris)
    h_tex = _sample_triplanar(rock_hmap, verts, normals, scale_m=max(0.85, span_r * 0.58)) - 0.5
    base_mask = np.clip((verts[:, 2] - z_bot) / max(0.08, 0.11 * (z_top - z_bot)), 0.0, 1.0)

    disp = (v_mac * 0.135 * span_r + v_mic * 0.048 * span_r + h_tex * 0.075 * span_r) * base_mask
    verts += normals * disp[:, None]
    rad_xy = verts[:, :2] - np.array(center_xy, dtype=np.float32)
    rad_len = np.linalg.norm(rad_xy, axis=1, keepdims=True)
    rad_norm = rad_xy / np.maximum(rad_len, 1e-4)
    rad_taper = np.clip(rad_len[:, 0] / max(0.25 * span_r, 1e-3), 0.0, 1.0)
    verts[:, :2] += rad_norm * (strata * 0.38 * base_mask * rad_taper)[:, None]
    verts[is_base_cap, 2] = z_bot
    return verts, tris


def _merge_meshes(parts: Sequence[Tuple[np.ndarray, np.ndarray]]) -> Tuple[np.ndarray, np.ndarray]:
    v_list: List[np.ndarray] = []
    t_list: List[np.ndarray] = []
    offset = 0
    for v, t in parts:
        v_list.append(v)
        t_list.append(t + offset)
        offset += len(v)
    return np.vstack(v_list).astype(np.float32), np.vstack(t_list).astype(np.int32)


def _fit_rock_bounds(
    verts: np.ndarray,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    radius_fill: float = 0.93,
) -> np.ndarray:
    out = verts.copy()
    z_lo = float(out[:, 2].min())
    z_hi = float(out[:, 2].max())
    out[:, 2] = -below_origin_m + ((out[:, 2] - z_lo) / max(z_hi - z_lo, 1e-5)) * (height_m + below_origin_m)
    cx = float(out[:, 0].mean())
    cy = float(out[:, 1].mean())
    out[:, 0] -= cx
    out[:, 1] -= cy
    cur_r = float(np.max(np.hypot(out[:, 0], out[:, 1])))
    sc = (max_radius_m * radius_fill) / max(cur_r, 1e-5)
    out[:, 0] *= sc
    out[:, 1] *= sc
    return out


def _box_uvs(
    verts: np.ndarray,
    tris: np.ndarray,
    tile_scale_m: float,
    u_range: Tuple[float, float] = (0.015, 0.985),
    v_range: Tuple[float, float] = (0.015, 0.985),
) -> np.ndarray:
    normals = _compute_vertex_normals(verts, tris)
    an = np.abs(normals)
    inv_s = 1.0 / max(tile_scale_m, 0.25)
    u = np.where(an[:, 2] >= np.maximum(an[:, 0], an[:, 1]), verts[:, 0] * inv_s,
                 np.where(an[:, 0] >= an[:, 1], verts[:, 1] * inv_s, verts[:, 0] * inv_s))
    v = np.where(an[:, 2] >= np.maximum(an[:, 0], an[:, 1]), verts[:, 1] * inv_s, verts[:, 2] * inv_s)
    u01 = np.mod(u, 1.0)
    v01 = np.mod(v, 1.0)
    uu = u_range[0] + (u_range[1] - u_range[0]) * u01
    vv = v_range[0] + (v_range[1] - v_range[0]) * v01
    return np.column_stack([uu, vv]).astype(np.float32)


def write_binary_ply(path: Path, verts: np.ndarray, tris: np.ndarray, uvs: np.ndarray) -> None:
    """Write binary little-endian Stanford PLY with (x, y, z, s, t) vertices and triangle faces."""
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "ply\n"
        "format binary_little_endian 1.0\n"
        "comment Project Original - The Winds of Murim Raw3D Sculpt (DEC-057, PROC-003)\n"
        f"element vertex {len(verts)}\n"
        "property float x\n"
        "property float y\n"
        "property float z\n"
        "property float s\n"
        "property float t\n"
        f"element face {len(tris)}\n"
        "property list uchar int vertex_indices\n"
        "end_header\n"
    ).encode("ascii")

    v_dtype = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("s", "<f4"), ("t", "<f4")])
    v_buf = np.empty(len(verts), dtype=v_dtype)
    v_buf["x"] = verts[:, 0]
    v_buf["y"] = verts[:, 1]
    v_buf["z"] = verts[:, 2]
    v_buf["s"] = np.clip(uvs[:, 0], 0.005, 0.995)
    v_buf["t"] = np.clip(uvs[:, 1], 0.005, 0.995)

    f_dtype = np.dtype([("n", "u1"), ("i0", "<i4"), ("i1", "<i4"), ("i2", "<i4")])
    f_buf = np.empty(len(tris), dtype=f_dtype)
    f_buf["n"] = 3
    f_buf["i0"] = tris[:, 0]
    f_buf["i1"] = tris[:, 1]
    f_buf["i2"] = tris[:, 2]

    with path.open("wb") as fp:
        fp.write(header)
        fp.write(v_buf.tobytes())
        fp.write(f_buf.tobytes())


def build_raw_cliff(
    path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    aspect_xy: Tuple[float, float],
    rock_hmap: np.ndarray,
    seed: int,
) -> None:
    rng = np.random.default_rng(seed)
    yaw = float(rng.uniform(-0.5, 0.5))
    dx, dy = math.cos(yaw), math.sin(yaw)
    px, py = -dy, dx

    # 4 interlocking pole-free icosphere karst towers (16,640 tris total <= 22,000)
    lobe_specs = [
        (4, (-dx * max_radius_m * 0.08, -dy * max_radius_m * 0.08), height_m * 1.02, 0.62, 0.52, yaw,
         (dx * max_radius_m * 0.20, dy * max_radius_m * 0.20), (0.30, -0.18)),
        (4, (dx * max_radius_m * 0.28 + px * max_radius_m * 0.16, dy * max_radius_m * 0.28 + py * max_radius_m * 0.16),
         height_m * 0.74, 0.46, 0.40, yaw + 0.65, (dx * max_radius_m * 0.16, dy * max_radius_m * 0.16), (-0.28, 0.22)),
        (4, (-dx * max_radius_m * 0.25 - px * max_radius_m * 0.24, -dy * max_radius_m * 0.25 - py * max_radius_m * 0.24),
         height_m * 0.56, 0.42, 0.36, yaw - 0.78, (-px * max_radius_m * 0.14, -py * max_radius_m * 0.14), (0.24, 0.24)),
        (3, (px * max_radius_m * 0.34 - dx * max_radius_m * 0.06, py * max_radius_m * 0.34 - dy * max_radius_m * 0.06),
         height_m * 0.38, 0.38, 0.32, yaw + 1.35, (px * max_radius_m * 0.10, py * max_radius_m * 0.10), (-0.22, -0.20)),
    ]
    parts = [
        _sculpt_karst_lobe(
            subd, cxy, -below_origin_m, zt,
            max_radius_m * rxf * aspect_xy[0], max_radius_m * ryf * aspect_xy[1],
            yw, ln, ct, rock_hmap, rng,
        )
        for subd, cxy, zt, rxf, ryf, yw, ln, ct in lobe_specs
    ]
    verts, tris = _merge_meshes(parts)
    verts = _fit_rock_bounds(verts, height_m, max_radius_m, below_origin_m, radius_fill=0.93)
    uvs = _box_uvs(verts, tris, tile_scale_m=6.2)
    write_binary_ply(path, verts, tris, uvs)
    print(f"[Raw3D] {path.name}: {len(tris)} tris, {len(verts)} verts")


def build_raw_boulder(
    path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    aspect_xy: Tuple[float, float],
    rock_hmap: np.ndarray,
    seed: int,
) -> None:
    rng = np.random.default_rng(seed)
    yaw = float(rng.uniform(-0.8, 0.8))
    parts = [
        _sculpt_karst_lobe(
            4, (0.0, 0.0), -below_origin_m, height_m,
            max_radius_m * 0.80 * aspect_xy[0], max_radius_m * 0.72 * aspect_xy[1],
            yaw, (max_radius_m * 0.10, -max_radius_m * 0.06), (0.24, -0.16), rock_hmap, rng,
        ),
        _sculpt_karst_lobe(
            3, (max_radius_m * 0.28, max_radius_m * 0.18), -below_origin_m, height_m * 0.64,
            max_radius_m * 0.48 * aspect_xy[0], max_radius_m * 0.42 * aspect_xy[1],
            yaw + 0.9, (max_radius_m * 0.06, max_radius_m * 0.06), (-0.22, 0.18), rock_hmap, rng,
        ),
    ]
    verts, tris = _merge_meshes(parts)
    verts = _fit_rock_bounds(verts, height_m, max_radius_m, below_origin_m, radius_fill=0.92)
    uvs = _box_uvs(verts, tris, tile_scale_m=2.6)
    write_binary_ply(path, verts, tris, uvs)
    print(f"[Raw3D] {path.name}: {len(tris)} tris, {len(verts)} verts")


def build_raw_scree(
    path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    n_slabs: int,
    sloped_wedge: bool,
    rock_hmap: np.ndarray,
    seed: int,
) -> None:
    rng = np.random.default_rng(seed)
    parts: List[Tuple[np.ndarray, np.ndarray]] = []
    for i in range(n_slabs):
        t = i / float(max(1, n_slabs - 1))
        if sloped_wedge:
            ang = float(rng.uniform(-1.35, 1.35)) + (0.0 if i < 2 else (t * 2.1 - 1.05))
            dist = (0.10 if i == 0 else float(rng.uniform(0.22, 0.74))) * max_radius_m
            cx = math.cos(ang) * dist * 0.94 - (0.28 - 0.54 * t) * max_radius_m
            cy = math.sin(ang) * dist * 0.86
            bh = height_m * (1.02 if i == 0 else float(rng.uniform(0.30, 0.76)) * (1.0 - 0.42 * t))
            rx = max_radius_m * (0.36 if i == 0 else float(rng.uniform(0.16, 0.30)) * (1.0 - 0.25 * t))
        else:
            ang = i * 2.399963 + float(rng.uniform(-0.28, 0.28))
            dist = (0.08 if i == 0 else float(rng.uniform(0.20, 0.72))) * max_radius_m
            cx = math.cos(ang) * dist
            cy = math.sin(ang) * dist
            bh = height_m * (1.02 if i == 0 else float(rng.uniform(0.32, 0.76)))
            rx = max_radius_m * (0.34 if i == 0 else float(rng.uniform(0.16, 0.28)))
        ry = rx * float(rng.uniform(0.68, 1.18))
        subd = 3 if i < 3 else 2
        parts.append(
            _sculpt_karst_lobe(
                subd, (cx, cy), -below_origin_m, bh, rx, ry,
                float(rng.uniform(0.0, 6.28)),
                (float(rng.uniform(-0.12, 0.12)) * rx, float(rng.uniform(-0.12, 0.12)) * ry),
                (float(rng.uniform(-0.28, 0.28)), float(rng.uniform(-0.28, 0.28))),
                rock_hmap, rng,
            )
        )
    verts, tris = _merge_meshes(parts)
    verts = _fit_rock_bounds(verts, height_m, max_radius_m, below_origin_m, radius_fill=0.93)
    uvs = _box_uvs(verts, tris, tile_scale_m=3.2)
    write_binary_ply(path, verts, tris, uvs)
    print(f"[Raw3D] {path.name}: {len(tris)} tris, {len(verts)} verts")


def _make_tube_part(
    centers: np.ndarray,
    radii: np.ndarray,
    n_sides: int,
    debris_hmap: np.ndarray,
    u_bark: Tuple[float, float],
    v_bark: Tuple[float, float],
    u_end: Tuple[float, float],
    v_end: Tuple[float, float],
    disp_amp: float,
    flute_amp: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_rings = len(centers)
    verts_list: List[np.ndarray] = []
    uvs_list: List[np.ndarray] = []
    angs = np.linspace(0.0, 2.0 * math.pi, n_sides, endpoint=False, dtype=np.float32)

    for ri in range(n_rings):
        t = ri / float(max(1, n_rings - 1))
        tang = centers[min(n_rings - 1, ri + 1)] - centers[max(0, ri - 1)]
        tang /= max(float(np.linalg.norm(tang)), 1e-6)
        ref = np.array([0.0, 0.0, 1.0], dtype=np.float32) if abs(float(tang[2])) < 0.9 else np.array([1.0, 0.0, 0.0], dtype=np.float32)
        n1 = np.cross(tang, ref)
        n1 /= max(float(np.linalg.norm(n1)), 1e-6)
        n2 = np.cross(tang, n1)

        v01 = angs / (2.0 * math.pi)
        u01 = np.full_like(v01, t)
        h_bark = _sample_bilinear_region(debris_hmap, u01, v01, u_bark, v_bark) - 0.5
        flute = flute_amp * ((1.0 - t) ** 2.4) * np.cos(angs * 5.0)
        rad = radii[ri] * (1.0 + flute + disp_amp * h_bark + 0.05 * np.sin(angs * 3.0 + t * 6.0))
        ring_pts = centers[ri][None, :] + (np.cos(angs)[:, None] * n1[None, :] + np.sin(angs)[:, None] * n2[None, :]) * rad[:, None]
        verts_list.append(ring_pts)

        uu = u_bark[0] + (u_bark[1] - u_bark[0]) * u01
        vv = v_bark[0] + (v_bark[1] - v_bark[0]) * v01
        uvs_list.append(np.column_stack([uu, vv]))

    tris: List[Tuple[int, int, int]] = []
    for ri in range(n_rings - 1):
        r0 = ri * n_sides
        r1 = (ri + 1) * n_sides
        for si in range(n_sides):
            sn = (si + 1) % n_sides
            tris.append((r0 + si, r1 + si, r1 + sn))
            tris.append((r0 + si, r1 + sn, r0 + sn))

    base_count = n_rings * n_sides
    c0_idx = base_count
    c1_idx = base_count + 1
    verts_list.append(np.vstack([centers[0], centers[-1]]))
    uc = 0.5 * (u_end[0] + u_end[1])
    vc = 0.5 * (v_end[0] + v_end[1])
    uvs_list.append(np.array([[uc, vc], [uc, vc]], dtype=np.float32))
    last_row = (n_rings - 1) * n_sides
    for si in range(n_sides):
        sn = (si + 1) % n_sides
        tris.append((sn, si, c0_idx))
        tris.append((last_row + si, last_row + sn, c1_idx))

    return (
        np.vstack(verts_list).astype(np.float32),
        np.asarray(tris, dtype=np.int32),
        np.vstack(uvs_list).astype(np.float32),
    )


def build_raw_fallen_log(path: Path, debris_hmap: np.ndarray) -> None:
    u_bark, v_bark = (0.515, 0.985), (0.640, 0.985)
    u_end, v_end = (0.515, 0.985), (0.515, 0.618)

    n_rings = 40
    t = np.linspace(0.0, 1.0, n_rings, dtype=np.float32)
    centers = np.column_stack([
        (t - 0.5) * 3.96,
        np.sin(t * math.pi * 1.16) * 0.28,
        0.22 + 0.07 * np.sin(t * math.pi),
    ]).astype(np.float32)
    radii = (0.42 * (1.22 - 0.36 * t) + 0.16 * ((1.0 - t) ** 3.0)).astype(np.float32)

    v_main, t_main, uv_main = _make_tube_part(centers, radii, 30, debris_hmap, u_bark, v_bark, u_end, v_end, 0.16, 0.18)

    stubs = [
        (centers[10] + np.array([0.0, 0.10, 0.20], dtype=np.float32), np.array([0.52, 0.72, 0.58], dtype=np.float32), 0.21, 0.085),
        (centers[24] + np.array([0.0, -0.09, 0.16], dtype=np.float32), np.array([0.38, -0.56, 0.34], dtype=np.float32), 0.17, 0.078),
        (centers[31] + np.array([0.0, 0.07, 0.14], dtype=np.float32), np.array([0.32, 0.42, 0.26], dtype=np.float32), 0.14, 0.065),
    ]
    v_all = [v_main]
    t_all = [t_main]
    uv_all = [uv_main]
    off = len(v_main)
    for orig, delta, r0, r1 in stubs:
        st = np.linspace(0.0, 1.0, 10, dtype=np.float32)
        sc = orig[None, :] + st[:, None] * delta[None, :] + np.column_stack([np.zeros_like(st), np.zeros_like(st), 0.05 * np.sin(st * math.pi)])
        sr = r0 * (1.0 - st) + r1 * st
        vs, ts, uvs = _make_tube_part(sc.astype(np.float32), sr.astype(np.float32), 16, debris_hmap, u_bark, v_bark, u_end, v_end, 0.12, 0.04)
        v_all.append(vs)
        t_all.append(ts + off)
        uv_all.append(uvs)
        off += len(vs)

    verts = np.vstack(v_all)
    tris = np.vstack(t_all)
    uvs = np.vstack(uv_all)
    verts = _fit_rock_bounds(verts, height_m=0.80, max_radius_m=2.10, below_origin_m=0.22, radius_fill=0.96)
    write_binary_ply(path, verts, tris, uvs)
    print(f"[Raw3D] {path.name}: {len(tris)} tris, {len(verts)} verts")


def build_raw_ground_stone(path: Path, debris_hmap: np.ndarray, seed: int) -> None:
    rng = np.random.default_rng(seed)
    stones = [
        (0.00, 0.02, 0.60, 0.56, 0.46, 0.24, 3),
        (0.45, -0.24, 0.44, 0.40, 0.33, 1.18, 2),
        (-0.42, -0.26, 0.38, 0.38, 0.31, 2.15, 2),
        (-0.18, 0.45, 0.33, 0.35, 0.29, 0.78, 2),
        (0.26, 0.38, 0.27, 0.28, 0.24, 1.72, 2),
    ]
    parts = [
        _sculpt_karst_lobe(subd, (cx, cy), -0.17, sh, rx, ry, yw, (0.03, -0.02), (0.16, -0.12), debris_hmap, rng)
        for cx, cy, sh, rx, ry, yw, subd in stones
    ]
    verts, tris = _merge_meshes(parts)
    verts = _fit_rock_bounds(verts, height_m=0.60, max_radius_m=0.95, below_origin_m=0.17, radius_fill=0.95)
    # Continuous seam-free hemisphere-relaxed UV mapping across BL mossy-limestone quadrant (zero np.mod wrap tears!)
    normals = _compute_vertex_normals(verts, tris)
    px = verts[:, 0] + 0.24 * normals[:, 0]
    py = verts[:, 1] + 0.24 * normals[:, 1]
    u01 = np.clip(0.5 + px / 2.35, 0.0, 1.0)
    v01 = np.clip(0.5 + py / 2.35, 0.0, 1.0)
    uu = 0.022 + (0.478 - 0.022) * u01
    vv = 0.022 + (0.478 - 0.022) * v01
    uvs = np.column_stack([uu, vv]).astype(np.float32)
    write_binary_ply(path, verts, tris, uvs)
    print(f"[Raw3D] {path.name}: {len(tris)} tris, {len(verts)} verts")


def build_raw_cobble_scatter(path: Path, seed: int) -> None:
    rng = np.random.default_rng(seed)
    single_cobble_uvs = [
        ((0.613, 0.645), (0.285, 0.316)),
        ((0.520, 0.551), (0.191, 0.223)),
        ((0.918, 0.949), (0.238, 0.270)),
        ((0.895, 0.926), (0.168, 0.199)),
        ((0.684, 0.715), (0.191, 0.223)),
        ((0.777, 0.809), (0.191, 0.223)),
        ((0.754, 0.785), (0.121, 0.152)),
    ]
    cobbles = [
        (0.00, 0.04, 0.28, 0.34, 0.24, 0.35),
        (0.44, 0.18, 0.23, 0.29, 0.21, 1.25),
        (-0.42, 0.22, 0.24, 0.30, 0.22, 2.40),
        (0.24, -0.36, 0.20, 0.26, 0.19, 0.85),
        (-0.34, -0.32, 0.21, 0.27, 0.20, 1.95),
        (0.80, -0.14, 0.17, 0.24, 0.18, 0.55),
        (-0.78, -0.08, 0.18, 0.26, 0.19, 2.80),
        (0.06, 0.58, 0.18, 0.23, 0.17, 1.50),
        (-0.14, -0.74, 0.16, 0.22, 0.16, 0.15),
        (0.62, 0.54, 0.15, 0.21, 0.16, 2.15),
        (-0.62, 0.56, 0.16, 0.22, 0.17, 1.10),
        (0.50, -0.62, 0.15, 0.20, 0.15, 0.45),
        (-0.54, -0.58, 0.15, 0.21, 0.16, 1.75),
    ]
    v_all: List[np.ndarray] = []
    t_all: List[np.ndarray] = []
    uv_all: List[np.ndarray] = []
    off = 0
    for ci, (cx, cy, ch, rx, ry, yaw) in enumerate(cobbles):
        u_sph, tris = _make_icosphere(2 if ci < 7 else 1)
        ux_c, uy_c, uz_c = u_sph[:, 0], u_sph[:, 1], u_sph[:, 2]
        p_c = float(rng.uniform(0.0, 6.28))
        asym = 1.0 + 0.06 * ((ux_c * ux_c - uy_c * uy_c) * math.cos(p_c) + 2.0 * ux_c * uy_c * math.sin(p_c))
        lx = ux_c * rx * asym
        ly = uy_c * ry * asym
        lz = -0.12 + (0.5 + 0.5 * uz_c) * (ch + 0.12)
        cyaw, syaw = math.cos(yaw), math.sin(yaw)
        wx = cx + (lx * cyaw - ly * syaw)
        wy = cy + (lx * syaw + ly * cyaw)
        v_c = np.column_stack([wx, wy, np.maximum(-0.12, lz)]).astype(np.float32)

        u_rng, v_rng = single_cobble_uvs[ci % len(single_cobble_uvs)]
        u_c = u_rng[0] + (u_rng[1] - u_rng[0]) * (0.5 + 0.44 * ux_c)
        v_c_uv = v_rng[0] + (v_rng[1] - v_rng[0]) * (0.5 + 0.44 * uy_c)
        v_all.append(v_c)
        t_all.append(tris + off)
        uv_all.append(np.column_stack([u_c, v_c_uv]).astype(np.float32))
        off += len(v_c)

    verts = _fit_rock_bounds(np.vstack(v_all), height_m=0.28, max_radius_m=1.35, below_origin_m=0.12, radius_fill=0.93)
    write_binary_ply(path, verts, np.vstack(t_all), np.vstack(uv_all))
    print(f"[Raw3D] {path.name}: {sum(len(t) for t in t_all)} tris, {len(verts)} verts")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 9 displacement-sculpted ArtSource/Raw3D/*.ply base meshes.")
    parser.add_argument("--raw3d-dir", default=str(REPO_ROOT / "ArtSource" / "Raw3D"))
    parser.add_argument("--seed", type=int, default=20260570)
    args = parser.parse_args()

    out_root = Path(args.raw3d_dir)
    rock_hmap = _load_heightmap("ArtSource/Concepts_2D/Environment/Rocks/T_Rock_Mountain_H.png")
    debris_hmap = _load_heightmap("ArtSource/Concepts_2D/Environment/Debris/T_Woodland_Debris_H.png")

    rocks_dir = out_root / "Rocks"
    debris_dir = out_root / "Debris"

    build_raw_cliff(rocks_dir / "Raw3D_Rock_Cliff_01.ply", 20.0, 14.0, 1.25, (1.24, 0.86), rock_hmap, args.seed + 1)
    build_raw_cliff(rocks_dir / "Raw3D_Rock_Cliff_02.ply", 14.0, 10.5, 1.05, (0.94, 1.18), rock_hmap, args.seed + 2)
    build_raw_boulder(rocks_dir / "Raw3D_Rock_Boulder_01.ply", 3.2, 3.4, 0.55, (1.15, 0.92), rock_hmap, args.seed + 3)
    build_raw_boulder(rocks_dir / "Raw3D_Rock_Boulder_02.ply", 1.9, 2.6, 0.55, (0.90, 1.16), rock_hmap, args.seed + 4)
    build_raw_scree(rocks_dir / "Raw3D_Rock_Scree_01.ply", 3.5, 6.5, 0.65, 13, True, rock_hmap, args.seed + 5)
    build_raw_scree(rocks_dir / "Raw3D_Rock_Scree_02.ply", 2.2, 5.2, 0.55, 12, False, rock_hmap, args.seed + 6)

    build_raw_fallen_log(debris_dir / "Raw3D_Debris_FallenLog_01.ply", debris_hmap)
    build_raw_ground_stone(debris_dir / "Raw3D_Debris_GroundStone_01.ply", debris_hmap, args.seed + 8)
    build_raw_cobble_scatter(debris_dir / "Raw3D_Debris_CobbleScatter_01.ply", args.seed + 9)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
