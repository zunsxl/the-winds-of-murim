"""Self-contained synthetic unit & pipeline tests for hair_groom.py and hero_groom.py.

Constructs compact low-poly head/scalp/body/strip meshes, textures, and settings in
tempfile.TemporaryDirectory() with zero reads from ArtSource/, Staging/, Saved/, or Content/.
"""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image

R2_DIR = Path(__file__).resolve().parent
if str(R2_DIR) not in sys.path:
    sys.path.insert(0, str(R2_DIR))

import core  # noqa: E402
import hair_groom as hg  # noqa: E402
import hair_mesh  # noqa: E402
import hero_core as hc  # noqa: E402
import hero_groom as hrg  # noqa: E402


def _write_png(path: Path, rgb: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb.astype('uint8'), mode='RGB').save(path)


def _uv_sphere_grid(center, rx, ry, rz, n_lat, n_lon):
    """Outward-oriented closed ellipsoid mesh returning (verts, tris)."""
    cx, cy, cz = center
    lats = np.linspace(0.08 * np.pi, 0.92 * np.pi, n_lat)
    lons = np.linspace(0.0, 2.0 * np.pi, n_lon, endpoint=False)
    la, lo = np.meshgrid(lats, lons, indexing='ij')
    pts = np.stack((
        cx + rx * np.sin(la) * np.cos(lo),
        cy + ry * np.sin(la) * np.sin(lo),
        cz + rz * np.cos(la),
    ), axis=-1).reshape(-1, 3)
    north = np.array([[cx, cy, cz + rz]], dtype='d')
    south = np.array([[cx, cy, cz - rz]], dtype='d')
    verts = np.vstack((pts, north, south))
    n_idx, s_idx = len(pts), len(pts) + 1
    tris = []
    for r in range(n_lat - 1):
        for c in range(n_lon):
            cn = (c + 1) % n_lon
            a, b = r * n_lon + c, r * n_lon + cn
            d, e = (r + 1) * n_lon + c, (r + 1) * n_lon + cn
            tris.append((a, d, e))
            tris.append((a, e, b))
    for c in range(n_lon):
        cn = (c + 1) % n_lon
        tris.append((n_idx, c, cn))
        bot = (n_lat - 1) * n_lon
        tris.append((s_idx, bot + cn, bot + c))
    tri = np.asarray(tris, dtype='i8')
    p = verts[tri]
    mid = p.mean(axis=1) - np.asarray(center, dtype='d')
    flip = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * mid).sum(axis=1) < 0.0
    tri[flip] = tri[flip, ::-1]
    return verts, tri


def _append_clay_tube(verts, tri, anchor_idx, out_dir):
    """Replace one vertex fan with a narrow closed clay tube to exercise membrane welding."""
    base_pt = verts[anchor_idx].copy()
    axis = out_dir / np.linalg.norm(out_dir)
    ref = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    t1 = np.cross(axis, ref)
    t1 /= np.linalg.norm(t1)
    t2 = np.cross(axis, t1)
    # Find incident faces and extract ordered ring around anchor_idx.
    inc = np.flatnonzero((tri == anchor_idx).any(axis=1))
    nxt = {}
    for f in tri[inc]:
        k = int(np.flatnonzero(f == anchor_idx)[0])
        nxt[int(f[(k + 1) % 3])] = int(f[(k + 2) % 3])
    ring0 = [next(iter(nxt))]
    while len(ring0) < len(nxt):
        ring0.append(nxt[ring0[-1]])
    m = len(ring0)
    # Pull ring0 tightly around base_pt (radius 0.35 mm) so harmonic plate collapses tube edges < 0.45 mm.
    angles = np.linspace(0.0, 2.0 * np.pi, m, endpoint=False)
    for idx, ang in zip(ring0, angles):
        verts[idx] = base_pt + 0.35 * (np.cos(ang) * t1 + np.sin(ang) * t2)
    extra_v = []
    rings = [ring0]
    for dist, rad in ((5.0, 0.32), (11.0, 0.28), (17.0, 0.24)):
        start = len(verts) + len(extra_v)
        for ang in angles:
            extra_v.append(base_pt + axis * dist + rad * (np.cos(ang) * t1 + np.sin(ang) * t2))
        rings.append(list(range(start, start + m)))
    # Reuse anchor_idx as the closed tip so zero orphaned vertices remain in the mesh.
    verts[anchor_idx] = base_pt + axis * 21.0
    tip_idx = anchor_idx
    verts = np.vstack((verts, np.asarray(extra_v, dtype='d')))
    new_tris = []
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(m):
            kn = (k + 1) % m
            new_tris.append((r0[k], r0[kn], r1[kn]))
            new_tris.append((r0[k], r1[kn], r1[k]))
    last = rings[-1]
    for k in range(m):
        new_tris.append((last[k], last[(k + 1) % m], tip_idx))
    keep = np.ones(len(tri), dtype=bool)
    keep[inc] = False
    tri = np.vstack((tri[keep], np.asarray(new_tris, dtype='i8')))
    return verts, tri, base_pt + axis * 17.0


def _build_resident_mesh():
    """Synthetic resident head in mm from nose (+X left, +Y back, +Z up) with hair, skin, cloth, tube, and bump."""
    verts, tri = _uv_sphere_grid((0.0, 55.0, 0.0), 55.0, 55.0, 55.0, n_lat=16, n_lon=22)
    # Add a raised skin/collar ridge on the +X lower side for sheet climb() clearance tests.
    ridge = (verts[:, 0] > 32.0) & (verts[:, 1] > 35.0) & (verts[:, 1] < 78.0) & (verts[:, 2] < -12.0) & (verts[:, 2] > -38.0)
    verts[ridge, 0] += 8.0
    # Add one sharp clay spike on the upper back crown to trigger blunt().
    spike = int(np.argmin(np.linalg.norm(verts - np.array([10.0, 92.0, 38.0]), axis=1)))
    verts[spike] += np.array([2.0, 12.0, 10.0])
    # Extrude a narrow clay-lock tube on the right side (-X) to trigger membrane() welding.
    tube_anchor = int(np.argmin(np.linalg.norm(verts - np.array([-55.0, 55.0, 5.0]), axis=1)))
    verts, tri, tube_mid = _append_clay_tube(verts, tri, tube_anchor, np.array([-1.0, 0.0, 0.0]))
    # Create a 3-band 32x32 texture: u < 0.35 dark hair, 0.35..0.75 warm skin, > 0.75 grey cloth.
    tex = np.zeros((32, 32, 3), dtype='uint8')
    tex[:, :11] = (46, 42, 40)
    tex[:, 11:24] = (220, 125, 95)
    tex[:, 24:] = (122, 120, 118)
    # Assign per-triangle UVs by region so hair, skin, and cloth are sharply separated.
    tri_mid = verts[tri].mean(axis=1)
    is_crown = (tri_mid[:, 2] > 18.0) & (tri_mid[:, 1] > 32.0)
    is_beard = (tri_mid[:, 1] < 38.0) & (tri_mid[:, 2] < -10.0) & (tri_mid[:, 2] > -52.0) & (np.abs(tri_mid[:, 0]) < 36.0)
    is_tube = np.linalg.norm(tri_mid - tube_mid, axis=1) < 16.0
    is_cloth = (tri_mid[:, 2] < -36.0) & (tri_mid[:, 1] > 55.0)
    u_val = np.where(is_crown | is_beard | is_tube, 0.15, np.where(is_cloth, 0.90, 0.55))
    uv = np.stack((np.repeat(u_val[:, None], 3, axis=1), np.full((len(tri), 3), 0.5)), axis=-1).astype('f')
    mesh = {
        'v': verts.astype('f'),
        'tri': tri.astype('i'),
        'uv': uv,
        'slot': np.zeros(len(tri), dtype='b'),
        'nose': np.array([0.0, -0.11, 1.52], dtype='d'),
        'height': np.float64(1.68),
    }
    return mesh, tex, tube_mid


def _build_resident_settings(tube_mid):
    """Comprehensive synthetic hair.json covering masses, swirl bun, beard plant/tip, lump weld, sheet edge/over, brows."""
    tx, ty, tz = (float(c) for c in tube_mid)
    return {
        'dye': '3a2e24',
        'grey': 0.06,
        'tone': 0.12,
        'bare': [{'ball': [0.0, 55.0, -54.0, 8.0]}],
        'bare_before': [{'ball': [0.0, 55.0, -55.0, 6.0]}],
        'masses': [
            {
                'name': 'crown',
                'take': [{'side': 'top', 'poly': [[-65, 30], [65, 30], [65, 118], [-65, 118]], 'depth': [16, 72]}],
                'drop': [{'side': 'front', 'poly': [[-10, 15], [10, 15], [10, 26], [-10, 26]], 'depth': [-10, 42]}],
                'also': [{'ball': [0.0, 55.0, 55.0, 10.0]}],
                'gate': {'light': 110, 'dark': 10, 'chroma': 35},
                'small': 4,
                'holes': 20,
                'goal': [{'side': 'back', 'poly': [[-65, 14], [65, 14], [65, 42], [-65, 42]], 'depth': [84, 120]}],
                'meets': ['bun'],
                'strokes': [{'line': [[0, 45, 52], [0, 72, 50], [0, 95, 36]], 'reach': 20, 'pull': 3.0}],
                'ledge': 5.0,
                'press': [{'ball': [-18.0, 75.0, 45.0, 9.0]}],
                'sink': 2.0,
                'taper': 8.0,
                'fair': 4,
                'fade': 8.0,
                'blend': 7.0,
                'clump': 12.0,
                'parting': 1.4,
                'layers': [
                    {'kind': 'base', 'count': 6, 'width': [6.0, 9.0], 'length': [28.0, 55.0],
                     'lift': [-0.3, 0.5], 'ragged': 6, 'bow': [0.2, 0.8], 'under': 8.0, 'tuck': -2.0},
                    {'kind': 'lock', 'count': 5, 'width': [4.0, 6.5], 'length': [24.0, 48.0],
                     'lift': [0.2, 1.0], 'dye': '4a3828', 'grey': 0.12, 'cross': 1.8},
                    {'kind': 'wire', 'count': 3, 'width': [2.5, 3.5], 'length': [22.0, 42.0],
                     'lift': [0.6, 1.4], 'curl': [0.2, 0.8]},
                ],
                'hairline': [
                    {'count': 5, 'length': [6.0, 11.0], 'width': [3.5, 5.5], 'up': [0.1, 0.8],
                     'fall': [0.0, 0.0, -0.3], 'shift': [-3.0, 2.0], 'bend': [0.0, 0.0, -0.4], 'dye': '4c3a2d',
                     'where': [{'side': 'front', 'poly': [[-60, 10], [60, 10], [60, 65], [-60, 65]], 'depth': [-10, 75]}]},
                    {'count': 3, 'length': [6.0, 10.0], 'flesh': 0.99},
                    {'count': 3, 'length': [6.0, 10.0], 'where': [{'ball': [200.0, 200.0, 200.0, 5.0]}]},
                ],
            },
            {
                'name': 'bun',
                'take': [{'ball': [0.0, 102.0, 14.0, 26.0]}],
                'small': 3,
                'holes': 10,
                'goal': [],
                'point': [{'ball': [0.0, 108.0, 12.0, 10.0]}],
                'swirl': 90.0,
                'calm': 4,
                'free': True,
                'layers': [
                    {'kind': 'lock', 'count': 4, 'width': [4.0, 6.0], 'length': [20.0, 38.0],
                     'lift': [0.1, 0.9], 'curl': [0.2, 0.6]},
                ],
            },
            {
                'name': 'beard',
                'take': [{'side': 'front', 'poly': [[-38, -54], [38, -54], [38, -10], [-38, -10]], 'depth': [-10, 42]}],
                'gate': {'light': 110, 'chroma': 40},
                'small': 4,
                'holes': 15,
                'keep': 0.45,
                'plant': 0.4,
                'facing': [0.0, -1.0, 0.0],
                'grow': 'all',
                'root': [{'side': 'front', 'poly': [[-38, -28], [38, -28], [38, -8], [-38, -8]], 'depth': [-10, 42]}],
                'goal': [],
                'point': [{'ball': [0.0, 28.0, -44.0, 14.0]}],
                'tip': [0.0, 18.0, -64.0],
                'loose': 2.0,
                'past': [0.45, 0.85],
                'spread': 0.35,
                'dye': '5a4e42',
                'grey': 0.14,
                'layers': [
                    {'kind': ['beard', 'lip'], 'layer': 'lock', 'count': 6, 'width': [4.0, 6.5],
                     'length': [18.0, 38.0], 'lift': [-0.2, 0.8]},
                ],
            },
        ],
        'lumps': [
            {
                'name': 'clay_lock',
                'take': [{'ball': [tx, ty, tz, 9.0]}],
                'small': 3,
                'holes': 10,
                'keep': 0.0,
            },
        ],
        'sheets': [
            {
                'name': 'side_lock',
                'guides': [
                    [[42.0, 50.0, 26.0], [50.0, 52.0, 5.0], [56.0, 54.0, -18.0], [58.0, 56.0, -40.0]],
                    [[38.0, 62.0, 24.0], [47.0, 64.0, 4.0], [54.0, 66.0, -18.0], [56.0, 68.0, -40.0]],
                ],
                'inside': [0.0, 55.0, 0.0],
                'clumps': 2,
                'edge': 2.5,
                'over': 14.0,
                'dye': '382a20',
                'layers': [
                    {'kind': 'base', 'count': 3, 'width': [5.0, 7.0], 'lift': [0.2, 0.8]},
                    {'kind': ['lock', 'fly'], 'count': 3, 'width': [3.0, 4.5], 'lift': [0.5, 1.2]},
                ],
            },
        ],
        'brows': [
            {'line': [[6.0, 14.0, 5.0], [16.0, 16.0, 5.5], [26.0, 14.0, 4.5]],
             'lean': [45.0, -5.0], 'count': 5, 'length': [6.0, 10.0], 'dye': '4a382c', 'bend': [0.0, 0.0, -0.3]},
            {'line': [[-6.0, 14.0, 5.0], [-16.0, 16.0, 5.5], [-26.0, 14.0, 4.5]],
             'lean': [45.0, -5.0], 'count': 5, 'length': [6.0, 10.0]},
        ],
    }


def _build_hero_body_and_hair():
    """Synthetic Hua Yan body+bun shell, open moulded back-hair patch, and 4 shoulder strips (metres)."""
    # 1. Closed head/bun + neck + torso body shell (body_slot=0, old_slot=SKIN).
    z_profile = np.array([
        (1.565, 0.045, 0.055, -0.015), (1.530, 0.076, 0.088, -0.020), (1.495, 0.082, 0.092, -0.020),
        (1.460, 0.070, 0.080, -0.020), (1.425, 0.052, 0.058, -0.020), (1.360, 0.138, 0.078, -0.010),
        (1.290, 0.132, 0.074, -0.010), (1.200, 0.120, 0.056, -0.012), (1.090, 0.128, 0.068, -0.010),
        (0.960, 0.135, 0.074, -0.010),
    ])
    n_z, n_ang = len(z_profile), 16
    angs = np.linspace(0.0, 2.0 * np.pi, n_ang, endpoint=False)
    body_pts = []
    for z, rx, ry, yc in z_profile:
        for a in angs:
            body_pts.append((rx * np.cos(a), yc + ry * np.sin(a), z))
    body_pts.append((0.0, -0.015, 1.580))
    body_pts.append((0.0, -0.010, 0.945))
    body_v = np.asarray(body_pts, dtype='d')
    top_i, bot_i = n_z * n_ang, n_z * n_ang + 1
    body_tris = []
    for r in range(n_z - 1):
        for c in range(n_ang):
            cn = (c + 1) % n_ang
            a, b = r * n_ang + c, r * n_ang + cn
            d, e = (r + 1) * n_ang + c, (r + 1) * n_ang + cn
            body_tris.append((a, d, e))
            body_tris.append((a, e, b))
    for c in range(n_ang):
        cn = (c + 1) % n_ang
        body_tris.append((top_i, c, cn))
        base = (n_z - 1) * n_ang
        body_tris.append((bot_i, base + cn, base + c))
    body_tri = np.asarray(body_tris, dtype='i8')
    # Ensure outward winding relative to centerline (0, -0.015, z).
    p = body_v[body_tri]
    mid = p.mean(axis=1)
    ref_c = np.column_stack((np.zeros(len(mid)), np.full(len(mid), -0.015), np.clip(mid[:, 2], 0.96, 1.56)))
    flip = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * (mid - ref_c)).sum(axis=1) < 0.0
    body_tri[flip] = body_tri[flip, ::-1]
    n_body_tri = len(body_tri)

    # 2. Open moulded back-hair sheet (body_slot=0, old_slot=HAIR) with rim z > 1.462 from right to left ear.
    h_rows, h_cols = 9, 13
    u_vals = np.linspace(-1.0, 1.0, h_cols)
    s_vals = np.linspace(0.0, 1.0, h_rows)
    hair_v = []
    for s in s_vals:
        for u in u_vals:
            theta = u * 1.48
            z_top = 1.502 - 0.024 * (u * u)
            z = z_top + (1.00 - z_top) * s
            rx = 0.088 + 0.075 * np.sin(0.75 * np.pi * s)
            ry = 0.105 + 0.045 * np.sin(0.70 * np.pi * s)
            hair_v.append((rx * np.sin(theta), -0.020 + ry * np.cos(theta), z))
    hair_v = np.asarray(hair_v, dtype='d')
    off_h = len(body_v)
    hair_tris = []
    for r in range(h_rows - 1):
        for c in range(h_cols - 1):
            a = off_h + r * h_cols + c
            b, d, e = a + 1, a + h_cols, a + h_cols + 1
            hair_tris.append((a, d, e))
            hair_tris.append((a, e, b))
    hair_tri = np.asarray(hair_tris, dtype='i8')

    # 3. Four disjoint over-shoulder flat strips (body_slot=2, old_slot=CARDS).
    strip_v_list, strip_t_list = [], []
    cur_off = len(body_v) + len(hair_v)
    strip_specs = (
        (-1.0, 0.085, -0.045, 1.495, 1.360),
        (1.0, 0.085, -0.045, 1.495, 1.360),
        (-1.0, 0.090, -0.015, 1.445, 1.220),
        (1.0, 0.090, -0.015, 1.445, 1.220),
    )
    for side, ax, ay, z0, z1 in strip_specs:
        zs = np.linspace(z0, z1, 7)
        pts = np.vstack([
            np.column_stack((np.full(7, side * (ax - 0.006)), np.full(7, ay), zs)),
            np.column_stack((np.full(7, side * (ax + 0.006)), np.full(7, ay), zs)),
        ])
        strip_v_list.append(pts)
        for r in range(6):
            a, b = cur_off + r, cur_off + 7 + r
            strip_t_list.append((a, a + 1, b + 1))
            strip_t_list.append((a, b + 1, b))
        cur_off += 14

    all_v = np.vstack((body_v, hair_v, *strip_v_list))
    all_tri = np.vstack((body_tri, hair_tri, np.asarray(strip_t_list, dtype='i8')))
    n_hair = len(hair_tri)
    n_strip = len(strip_t_list)
    body_slot = np.concatenate((
        np.zeros(n_body_tri + n_hair, dtype='i4'),
        np.full(n_strip, 2, dtype='i4'),
    ))
    old_slot = np.concatenate((
        np.full(n_body_tri, hc.SKIN, dtype='i4'),
        np.full(n_hair, hc.HAIR, dtype='i4'),
        np.full(n_strip, hc.CARDS, dtype='i4'),
    ))
    # Vary UVs smoothly across [0.1, 0.9] so dye() samples a range of luminances.
    t_idx = np.linspace(0.1, 0.9, len(all_tri))
    body_uv = np.stack((
        np.column_stack((t_idx, np.clip(t_idx + 0.02, 0.0, 1.0), t_idx)),
        np.column_stack((t_idx, t_idx, np.clip(t_idx + 0.02, 0.0, 1.0))),
    ), axis=-1).astype('f')
    part = np.arange(n_body_tri, n_body_tri + n_hair, dtype='i8')
    dump_dict = {
        'body_v': all_v.astype('f'),
        'body_tri': all_tri.astype('i4'),
        'body_slot': body_slot,
        'body_uv': body_uv,
        'old_slot': old_slot,
    }
    return dump_dict, part


def _build_hero_files(tmp: Path):
    """Write all synthetic Hua Yan fixtures into tmp and return (dump_dict, part, hero_settings, locks)."""
    dump_dict, part = _build_hero_body_and_hair()
    hero_dir = tmp / 'hero'
    hero_dir.mkdir(parents=True, exist_ok=True)
    np.savez(hero_dir / 'source.npz', **dump_dict)
    np.savez(hero_dir / 'hair_part.npz', hair=part)
    np.savez(hero_dir / 'surface.npz', v=dump_dict['body_v'], tri=dump_dict['body_tri'], slot=dump_dict['old_slot'])
    # 32x32 synthetic rose-brown hair gradient texture (includes low & high sRGB values).
    gx, gy = np.meshgrid(np.linspace(0.0, 1.0, 32), np.linspace(0.0, 1.0, 32))
    tex = np.stack((
        8.0 + 185.0 * gx,
        5.0 + 115.0 * (0.5 * gx + 0.5 * gy),
        5.0 + 110.0 * (0.5 * gx + 0.5 * gy),
    ), axis=-1).clip(0, 255)
    _write_png(tmp / 'pinned_maps' / 'T_HuaYan_Body_D.png', tex)
    hero_settings = {
        'dye': [2.2, 2.1, 2.15],
        'rows': 6,
        'even': 0.25,
        'fine': 2,
        'fly': 1,
        'fray': 3,
        'bridges': 2,
        'inner': [1.0, 0.56, 0.5],
        'front': 0.8,
        'mend': [
            [[-45.0, 62.0, 1515.0], [-50.0, 68.0, 1495.0], [-55.0, 72.0, 1475.0], [-60.0, 74.0, 1455.0]],
        ],
    }
    locks = [
        {
            'name': 'centre right', 'view': 180, 'under': 0.008, 'around': 140.0,
            'line': [
                [18.0, 1495.0, 36.0], [26.0, 1420.0, 34.0, 2.0], [28.0, 1340.0, 32.0, 3.0],
                [20.0, 1240.0, 28.0], [16.0, 1140.0, 20.0], [10.0, 1040.0, 8.0],
            ],
        },
        {
            'name': 'thin left', 'view': 180, 'bare': True, 'around': 120.0, 'fine': 2, 'fly': 1, 'fray': 3,
            'line': [
                [-20.0, 1495.0, 14.0], [-28.0, 1415.0, 13.0], [-30.0, 1330.0, 12.0],
                [-24.0, 1230.0, 10.0], [-18.0, 1130.0, 7.0],
            ],
        },
        {
            'name': 'side loop ear', 'view': 260, 'proud': 0.006, 'calm': 8.0, 'around': 120.0, 'fine': 1, 'fly': 1, 'fray': 2,
            'line': [
                [15.0, 1480.0, 24.0], [25.0, 1410.0, 22.0], [35.0, 1330.0, 20.0],
                [42.0, 1240.0, 16.0], [45.0, 1150.0, 10.0],
            ],
        },
    ]
    cast25 = tmp / 'cast' / '25'
    cast25.mkdir(parents=True, exist_ok=True)
    (cast25 / 'hair.json').write_text(json.dumps(hero_settings), encoding='utf-8')
    (cast25 / 'locks.json').write_text(json.dumps(locks), encoding='utf-8')
    return dump_dict, part, hero_settings, locks


@contextlib.contextmanager
def _patch_resident_env(tmp: Path, mesh: dict, tex: np.ndarray, spec: dict, person_id: int = 1):
    """Redirect resident hair_groom / hair_mesh / core paths into tmp with zero repo asset reads."""
    p = core.person(person_id)
    mesh_dir = tmp / 'mesh'
    mesh_dir.mkdir(parents=True, exist_ok=True)
    np.savez(mesh_dir / f'{person_id:02d}.npz', **mesh)
    tex_dir = tmp / 'pinned' / 'Textures' / p.key
    _write_png(tex_dir / f'T_SJ_{p.key}_D.png', tex)
    _write_png(tex_dir / f'T_SJ_{p.key}_Face_D.png', tex)
    cast_dir = tmp / 'cast' / f'{person_id:02d}'
    cast_dir.mkdir(parents=True, exist_ok=True)
    (cast_dir / 'hair.json').write_text(json.dumps(spec), encoding='utf-8')
    groom_dir = tmp / 'groom'
    with (
        mock.patch.object(hair_mesh, 'FOLDER', mesh_dir),
        mock.patch.object(core, 'PINNED_STAGE', tmp / 'pinned'),
        mock.patch.object(core, 'MAPS', tmp / 'maps'),
        mock.patch.object(core, 'CAST', tmp / 'cast'),
        mock.patch.object(hg, 'FOLDER', groom_dir),
    ):
        yield groom_dir


@contextlib.contextmanager
def _patch_hero_env(tmp: Path, include_surface: bool = True):
    """Redirect hero_groom / hero_core / core paths into tmp with zero repo asset reads."""
    hero_dir = tmp / 'hero'
    surface_path = hero_dir / ('surface.npz' if include_surface else 'missing_surface.npz')
    with (
        mock.patch.object(hc, 'HERE', hero_dir),
        mock.patch.object(hc, 'DUMP', hero_dir / 'source.npz'),
        mock.patch.object(hc, 'PART', hero_dir / 'hair_part.npz'),
        mock.patch.object(hc, 'GROOM', hero_dir / 'groom.npz'),
        mock.patch.object(hc, 'SURFACE', surface_path),
        mock.patch.object(hc, 'PINNED_MAPS', tmp / 'pinned_maps'),
        mock.patch.object(hc, 'SIZE', 32),
        mock.patch.object(core, 'CAST', tmp / 'cast'),
    ):
        yield hero_dir / 'groom.npz'


class TestHairGroomMathAndValidation(unittest.TestCase):
    """Unit tests for hair_groom math helpers, selection primitives, and error guards."""

    def test_ease_unit_linear_and_curve(self):
        self.assertAlmostEqual(float(hg.ease(-1.0)), 0.0)
        self.assertAlmostEqual(float(hg.ease(0.5)), 0.5)
        self.assertAlmostEqual(float(hg.ease(2.0)), 1.0)
        vals = hg.ease(np.linspace(0.0, 1.0, 9))
        self.assertTrue(np.all(np.diff(vals) >= 0.0))

        n = hg.unit(np.array([[3.0, 4.0, 0.0], [0.0, 0.0, 0.0]]))
        self.assertAlmostEqual(float(np.linalg.norm(n[0])), 1.0, places=6)
        self.assertTrue(np.allclose(n[1], 0.0))

        lin = hg.linear('0580ff')
        self.assertAlmostEqual(float(lin[0]), (5.0 / 255.0) / 12.92, places=6)
        self.assertGreater(float(lin[1]), 0.2)
        self.assertAlmostEqual(float(lin[2]), 1.0, places=6)

        knots_s = np.array([0.0, 0.3, 0.7, 1.0])
        knots_y = np.array([0.0, 2.0, 1.0, 4.0])
        sampled = hg.curve(knots_s, knots_y, knots_s)
        self.assertTrue(np.allclose(sampled, knots_y, atol=1e-9))

    def test_inside_and_pick_all_modes(self):
        square = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]]
        pts = np.array([[5.0, 5.0], [-1.0, 5.0], [5.0, 0.0], [15.0, 5.0]])
        hits = hg.inside(pts, square)
        self.assertTrue(hits[0])
        self.assertFalse(hits[1])
        self.assertFalse(hits[3])

        verts = np.array([[5.0, 5.0, 5.0], [50.0, 50.0, 50.0], [5.0, 5.0, 40.0]])
        self.assertFalse(hg.pick(verts, None).any())
        ball = hg.pick(verts, [{'ball': [5.0, 5.0, 5.0, 2.0]}])
        self.assertEqual(ball.tolist(), [True, False, False])
        for side in hg.PLANE:
            sel = hg.pick(verts, [{'side': side, 'poly': square, 'depth': (0.0, 10.0)}])
            self.assertEqual(sel.tolist(), [True, False, False])

    def test_validation_errors_and_empty_away(self):
        mesh, tex, tube_mid = _build_resident_mesh()
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            bad_keys = {'dye': '332211', 'unknown_flag': True}
            with _patch_resident_env(tmp, mesh, tex, bad_keys):
                with self.assertRaisesRegex(ValueError, 'Unknown hair settings'):
                    hg.Groom(1)

            empty_mass = {
                'dye': '332211',
                'masses': [{'name': 'void', 'take': [{'ball': [500.0, 500.0, 500.0, 5.0]}], 'goal': [], 'layers': []}],
            }
            with _patch_resident_env(tmp, mesh, tex, empty_mass):
                with self.assertRaisesRegex(ValueError, 'finds no hair'):
                    hg.Groom(1)

            spec = _build_resident_settings(tube_mid)
            spec['masses'] = [{
                'name': 'no_goal',
                'take': [{'ball': [0.0, 55.0, 55.0, 25.0]}],
                'small': 3,
                'goal': [],
                'layers': [],
            }]
            spec['lumps'], spec['sheets'], spec['brows'] = [], [], []
            with _patch_resident_env(tmp, mesh, tex, spec):
                g = hg.Groom(1)
                dist_empty = g.body.away(g.body.v, np.zeros(len(g.body.v), dtype=bool), limit=25.0)
                self.assertTrue(np.allclose(dist_empty, 25.0))
                with self.assertRaisesRegex(ValueError, '0 goal points'):
                    g.solve()


class TestHairGroomPipeline(unittest.TestCase):
    """End-to-end resident hair_groom pipeline, determinism, clearance, and fault-filtering tests."""

    @classmethod
    def setUpClass(cls):
        cls.mesh, cls.tex, cls.tube_mid = _build_resident_mesh()
        cls.spec = _build_resident_settings(cls.tube_mid)
        cls._td = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._td.name)
        with _patch_resident_env(cls.tmp, cls.mesh, cls.tex, cls.spec) as groom_dir:
            cls.groom_dir = groom_dir
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                cls.groom1 = hg.solve(1)
            cls.solve_log = buf.getvalue()
            cls.out_path = hg.path(1)
            with np.load(cls.out_path) as d1:
                cls.data1 = {k: d1[k].copy() for k in d1.files}

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_solve_end_to_end_and_deterministic(self):
        self.assertEqual(self.out_path, self.groom_dir / '01.npz')
        self.assertTrue(self.out_path.is_file())
        self.assertIn('GROOM 01', self.solve_log)

        # Determinism: second identical run produces bit-exact output.
        with _patch_resident_env(self.tmp, self.mesh, self.tex, self.spec):
            with contextlib.redirect_stdout(io.StringIO()):
                hg.solve(1)
            with np.load(self.out_path) as d2:
                for key in ('p', 'n', 'uv', 'size', 'dye', 'cover', 'weld', 'layer', 'tag'):
                    self.assertTrue(np.array_equal(self.data1[key], d2[key]), f'Non-deterministic array: {key}')

        # Behavioral invariants on saved groom.
        data1 = self.data1
        size = data1['size']
        self.assertGreater(len(size), 15)
        self.assertEqual(int(size.prod(axis=1).sum()), len(data1['p']))
        expected_tris = int((2 * (size[:, 0] - 1) * (size[:, 1] - 1)).sum())
        self.assertIn(f'GROOM 01 {expected_tris} triangles', self.solve_log)
        self.assertTrue(np.all(np.isin(size[:, 1], (2, 3))))
        self.assertTrue(np.all(size[:, 0] >= 3))
        self.assertTrue(np.all((data1['uv'] >= 0.0) & (data1['uv'] <= 1.0)))
        n_len = np.linalg.norm(data1['n'], axis=1)
        self.assertTrue(np.allclose(n_len, 1.0, atol=1e-4))
        self.assertTrue(np.all((data1['dye'] >= 0.0) & (data1['dye'] <= 1.0)))
        self.assertTrue(np.all((data1['cover'] >= 0.0) & (data1['cover'] <= 1.0)))
        # Crown sinks inward under the cards relative to fair surface along outward normals.
        crown_own = self.groom1.own['crown']
        sink_proj = ((self.groom1.new - self.groom1.fair) * self.groom1.normal).sum(axis=1)
        self.assertLess(float(sink_proj[crown_own].mean()), -0.2)
        # Vanished clay_lock tube (keep=0) must produce welded vertices collapsed onto one point.
        welded = np.flatnonzero(data1['weld'] >= 0)
        self.assertGreater(len(welded), 0)
        self.assertTrue(np.allclose(data1['new'][welded], data1['new'][welded[0]], atol=1e-4))
        # Mass Laplace potential phi runs from 0 at root to 1 at goal.
        crown_mass, _ = self.groom1.fields['crown']
        self.assertAlmostEqual(float(crown_mass.phi.min()), 0.0, places=5)
        self.assertAlmostEqual(float(crown_mass.phi.max()), 1.0, places=5)
        # All five layers populated (base, lock, fly, hairline, brow).
        self.assertEqual(set(data1['layer'].tolist()), set(range(len(hg.LAYERS))))
        # Tags include 0 (scalp), 1 (sheet), 2 (beard plant).
        self.assertTrue({0, 1, 2}.issubset(set(data1['tag'].tolist())))
        self.assertEqual(set(self.groom1.fields), {'crown', 'bun', 'beard'})

    def test_edge_branches_clear_climb_and_card_guards(self):
        g = self.groom1
        saved_cards = list(g.cards)
        try:
            crown_mass, _ = g.fields['crown']
            rng = np.random.default_rng(7)

            # Mass.level with path far from form hits empty-near fallback.
            far_path = np.array([[500.0, 500.0, 500.0], [510.0, 500.0, 500.0]])
            lvl = crown_mass.level(far_path, 2.0, 0.0, 1.0, rng)
            self.assertTrue(0.4 <= lvl <= 0.6)

            # Mass.drift exceeding 2.6 mm gap returns original path/normal.
            base_p = np.column_stack((np.zeros(6), np.linspace(50.0, 70.0, 6), np.full(6, 55.0)))
            base_n = np.tile(np.array([[0.0, 0.0, 1.0]]), (6, 1))
            dp, dn = crown_mass.drift(base_p, base_n, 200.0, rng)
            self.assertIs(dp, base_p)
            self.assertIs(dn, base_n)

            # Groom.comb skips lines shorter than 4 steps (thin-edge flap guard).
            before_comb = len(g.cards)
            g.comb(crown_mass, 'lock', {'kind': 'lock', 'count': 2, 'width': [4.0, 5.0],
                                        'length': [2.0, 3.0], 'lift': [0.1, 0.5]})
            self.assertEqual(len(g.cards), before_comb)

            # Groom.card skips paths shorter than 3 mm.
            before = len(g.cards)
            g.card('lock', 'lock', np.array([[0.0, 55.0, 55.0], [1.0, 55.0, 55.0]]),
                   np.array([[0.0, 0.0, 1.0], [0.0, 0.0, 1.0]]), np.array([4.0, 4.0]),
                   lambda t: 0.0 * t, np.array([0.2, 0.2, 0.2, 0.0]))
            self.assertEqual(len(g.cards), before)

            # Groom.card nudges collapsed UV rows apart for both < 0.9 and >= 0.9.
            long_p = np.column_stack((np.zeros(5), np.linspace(45.0, 75.0, 5), np.full(5, 55.0)))
            long_n = np.tile(np.array([[0.0, 0.0, 1.0]]), (5, 1))
            for flat_v in ((0.5, 0.5), (0.95, 0.95)):
                g.card('lock', 'lock', long_p, long_n, np.full(5, 4.0),
                       lambda t: 0.0 * t, np.array([0.2, 0.2, 0.2, 0.0]), v=flat_v)
                uv_rows = g.cards[-1]['uv'][:, 0, 1]
                self.assertTrue(np.all(np.abs(np.diff(uv_rows)) > 0.0))

            # Groom.clear pushes penetrating points outside the head surface.
            pen_pts = np.column_stack((np.linspace(0.0, 20.0, 8), np.full(8, 55.0), np.full(8, 51.0)))
            pen_n = np.tile(np.array([[0.0, 0.0, 1.0]]), (8, 1))
            cleared, cleared_n = g.clear(pen_pts, pen_n, least=2.0)
            self.assertGreater(g.skin.read(cleared)['height'][4:].min(), 1.2)
            self.assertTrue(np.allclose(np.linalg.norm(cleared_n, axis=1), 1.0, atol=1e-6))

            # Groom.climb lifts points under a surface along `away`, leaves clear points intact.
            under_pts = np.column_stack((np.full(8, 52.0), np.linspace(45.0, 65.0, 8), np.full(8, -24.0)))
            away = np.tile(np.array([[1.0, 0.0, 0.0]]), (8, 1))
            lifted = g.climb(under_pts, away, reach=16.0, least=1.5)
            self.assertGreater(lifted[:, 0].max(), under_pts[:, 0].max() + 2.0)
            clear_pts = under_pts + np.array([40.0, 0.0, 0.0])
            unchanged = g.climb(clear_pts, away, reach=8.0, least=1.5)
            self.assertTrue(np.allclose(unchanged, clear_pts))

            # Groom.brow skips points whose surface lies > 9 mm behind the ridge.
            g.seed('brow_skip')
            count_before = len(g.cards)
            g.brow({
                'line': [[0.0, 0.0, 140.0], [10.0, 0.0, 140.0]],
                'lean': [45.0, 0.0], 'count': 16, 'length': [6.0, 8.0],
            })
            self.assertLess(len(g.cards) - count_before, 16)
        finally:
            g.cards = saved_cards

    def test_shorten_and_sound_fault_classification(self):
        g = self.groom1
        saved_cards = list(g.cards)
        try:
            def _make_card(p, n=None, layer='lock', tag=0):
                rows, rails = p.shape[:2]
                if n is None:
                    n = np.broadcast_to(np.array([[[0.0, 0.0, 1.0]]]), p.shape).copy()
                uv = np.zeros((rows, rails, 2), dtype='d')
                uv[:, :, 0] = np.linspace(0.4, 0.45, rails)[None, :]
                uv[:, :, 1] = np.linspace(0.95, 0.1, rows)[:, None]
                return {
                    'p': p.copy(), 'n': n.copy(), 'uv': uv, 'dye': np.array([0.2, 0.2, 0.2, 0.0]),
                    'tag': tag, 'layer': hg.LAYERS.index(layer), 'root': p[0].mean(0), 'rank': 0.5,
                    'rows': rows, 'rails': rails,
                }

            # 1. shorten() with share <= 0.75 and share > 0.75.
            y_vals = np.linspace(55.0, 85.0, 6)
            base_grid = np.stack((
                np.column_stack((np.full(6, -2.0), y_vals, np.full(6, 56.0))),
                np.column_stack((np.full(6, 2.0), y_vals, np.full(6, 56.0))),
            ), axis=1)
            c_low = _make_card(base_grid)
            _, _, g_low = hg.Groom.shorten(c_low, np.column_stack(([-8.0, -4.0, 0.0, 1.0, 1.0, 1.0],
                                                                   [-8.0, -4.0, 0.0, 1.0, 1.0, 1.0])))
            self.assertEqual(len(g_low), 6)
            c_hi = _make_card(base_grid)
            _, _, g_hi = hg.Groom.shorten(c_hi, np.column_stack(([-10.0, -5.0, 0.0, 1.0, 1.0, 1.0],
                                                                 [-10.0, -5.0, 0.0, 1.0, 1.0, 1.0])))
            self.assertEqual(len(g_hi), 5)

            # 2. sound() on unshrunk front/side sphere surface (exact radius ~54.5 mm on flat facets).
            ang = np.linspace(0.2, 0.75, 6)
            # Place on the unshrunk front-upper-right face (-Y, +Z, X=0).
            def _arc(radii, angles):
                pts = np.stack((
                    np.column_stack((np.full(len(angles), -1.2), 55.0 - radii * np.sin(angles), radii * np.cos(angles))),
                    np.column_stack((np.full(len(angles), 1.2), 55.0 - radii * np.sin(angles), radii * np.cos(angles))),
                ), axis=1)
                return pts, hg.unit(pts - np.array([0.0, 55.0, 0.0]))

            p_clean, n_clean = _arc(np.array([54.5, 56.0, 56.5, 56.5, 56.5, 56.5]), ang)
            # Snap row 0 of clean/bridging cards directly onto self.new skin foot so root clearance is ~ -0.2 mm.
            foot0 = g.skin.read(p_clean[0])
            p_clean[0] = foot0['foot'] - 0.2 * foot0['n']
            p_br, n_br = _arc(np.array([54.5, 72.0, 76.0, 76.0, 72.0, 55.5]), ang)
            p_br[0] = p_clean[0].copy()
            foot_end = g.skin.read(p_br[-1])
            p_br[-1] = foot_end['foot'] + 0.8 * foot_end['n']

            # Long chord from deep inside to far side so first cut still lands > 6 mm deep, triggering 2nd cut.
            ang_deep = np.array([0.1, 1.55, 1.70, 1.85, 2.00, 2.15])
            p_deep, n_deep = _arc(np.array([42.0, 57.0, 57.0, 57.0, 57.0, 57.0]), ang_deep)

            p_off = p_clean + np.array([0.0, -8.0, 8.0])
            p_buried = p_clean * 0.5 + np.array([0.0, 27.5, 0.0])
            p_fold = p_clean.copy()
            p_fold[3:] = p_clean[2:None:-1]
            p_twist, n_twist = p_clean.copy(), n_clean.copy()
            p_twist[2, 0], p_twist[2, 1] = p_twist[2, 1].copy(), p_twist[2, 0].copy()
            n_twist[2, 1] = -n_twist[2, 1]

            g.cards = [
                _make_card(p_clean, n_clean),
                _make_card(p_br, n_br, tag=1),
                _make_card(p_deep, n_deep),
                _make_card(p_off, n_clean),
                _make_card(p_buried, n_clean),
                _make_card(p_br, n_br, tag=0),
                _make_card(p_fold, n_clean),
                _make_card(p_twist, n_twist),
            ]
            lost = g.sound()
            self.assertGreaterEqual(lost.get('off the skin', 0), 1)
            self.assertGreaterEqual(lost.get('buried', 0), 1)
            self.assertGreaterEqual(lost.get('bridging', 0), 1)
            self.assertGreaterEqual(lost.get('folded', 0), 1)
            self.assertGreaterEqual(len(g.cards), 2)
        finally:
            g.cards = saved_cards


class TestHeroGroomUnitAndPipeline(unittest.TestCase):
    """Unit and end-to-end tests for Hua Yan's hero_groom.py."""

    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._td.name)
        cls.dump_dict, cls.part, cls.settings, cls.locks = _build_hero_files(cls.tmp)
        captured = {}
        orig_light = hrg.Groom.light

        def _fast_light(inst, size, p, n, cell=0.02, near=0.0015, far=0.009):
            captured['groom'] = inst
            return orig_light(inst, size, p, n, cell=cell, near=near, far=far)

        with _patch_hero_env(cls.tmp, include_surface=True) as groom_path:
            buf = io.StringIO()
            with mock.patch.object(hrg.Groom, 'light', _fast_light), contextlib.redirect_stdout(buf):
                hrg.main()
            cls.main_log = buf.getvalue()
            cls.groom_path = groom_path
            with np.load(groom_path) as d1:
                cls.main_data = {k: d1[k].copy() for k in d1.files}
        cls.groom = captured['groom']

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_reach_outer_and_resample_helpers(self):
        row_wide = np.zeros(80, dtype=bool)
        row_wide[5:15] = True
        row_wide[20:50] = True
        self.assertEqual(hrg.reach(row_wide, thin=22), 50)
        row_thin = np.zeros(80, dtype=bool)
        row_thin[10:20] = True
        self.assertEqual(hrg.reach(row_thin, thin=22), 20)

        # outer() enforces face · n >= least even when starting nearly opposite.
        p = np.zeros((4, 3, 3), dtype='d')
        for r in range(4):
            for c in range(3):
                p[r, c] = (c * 0.01, 0.0, 1.4 - r * 0.02)
        n_in = np.tile(np.array([[[0.98, 0.2, 0.0]]]), (4, 3, 1))
        n_in /= np.linalg.norm(n_in, axis=2, keepdims=True)
        n_out = hrg.outer(p, n_in.copy(), 0.5)
        self.assertTrue(np.allclose(np.linalg.norm(n_out, axis=2), 1.0, atol=1e-6))
        self.assertGreater(np.abs(n_out[:, :, 1]).min(), 0.45)

        pts = np.array([[0.0, 0.0, 1.5], [0.02, 0.01, 1.4], [0.0, 0.02, 1.3], [-0.01, 0.01, 1.2]])
        smooth = hrg.resample(pts, rows=11)
        self.assertEqual(smooth.shape, (11, 3))
        self.assertTrue(np.all(np.diff(smooth[:, 2]) < 0.0))

    def test_face_front_tuck_determinism_and_save_without_surface(self):
        g = self.groom
        saved = (g.cards, g.rng, g.loose)
        try:
            # Verify Fall geometry, rim_line monotonicity, root cover, & dye linear range.
            self.assertGreater(g.fall.width(1.30, 1.0), 0.05)
            self.assertGreater(g.fall.width(1.30, -1.0), 0.05)
            self.assertGreater(float(g.fall.out(0.0, 1.30)), float(g.fall.body(0.0, 1.30)))
            self.assertTrue(np.all(np.diff(g.u) > 0.0))
            self.assertTrue(np.all(g.rim[:, 2] > 1.462))
            self.assertGreater(g.cover(g.root(0.85, 0.008)), 0.002)
            self.assertTrue(np.all((g.tint > 0.0) & (g.tint < 4.0)))
            # Verify path descends monotonically and stays outside body back surface.
            line = g.path(0.0, 0.5, 1.08, 0.2, 0.005, 0.012, rows=15)
            self.assertTrue(np.all(np.diff(line[:, 2]) < 0.0))
            body_y = g.fall.body(line[3:, 0], line[3:, 2])
            self.assertTrue(np.all(line[3:, 1] >= body_y))

            # tuck() upward propagation: row 0 inside head (push=0), rows 2..4 protrude above rim (gone < 30mm).
            tuck_p = np.zeros((10, 2, 3), dtype='d')
            y_steps = (0.045, 0.060, 0.084, 0.094, 0.096, 0.094, 0.092, 0.090, 0.088, 0.086)
            for r, y_val in enumerate(y_steps):
                z_val = 1.538 - r * 0.005
                tuck_p[r, 0] = (-0.004, y_val, z_val)
                tuck_p[r, 1] = (0.004, y_val, z_val)
            tucked = g.tuck(tuck_p, hidden=True)
            self.assertLess(float(tucked[0, :, 1].mean()), float(tuck_p[0, :, 1].mean()))
            self.assertLess(float(tucked[2, :, 1].mean()), float(tuck_p[2, :, 1].mean()))

            # Determinism & card taper/rail invariants: resetting RNGs yields bit-exact cards.
            g.rng, g.loose, g.cards = np.random.default_rng(2525), np.random.default_rng(77), []
            g.walls(count=1)
            g.veil(count=2)
            g.baby(count=2)
            g.mend()
            g.face_front()
            # Wide 'base' card uses 3 rails and tapers narrower toward its tip.
            base_card = next(c for c in g.cards if c['layer'] == hrg.BASE and not c['placed'])
            self.assertEqual(base_card['p'].shape[1], 3)
            widths = np.linalg.norm(base_card['p'][:, -1] - base_card['p'][:, 0], axis=1)
            self.assertLess(float(widths[-1]), float(widths[len(widths) // 2]))
            first_cards = [(c['p'].copy(), c['uv'].copy()) for c in g.cards]
            g.rng, g.loose, g.cards = np.random.default_rng(2525), np.random.default_rng(77), []
            g.walls(count=1)
            g.veil(count=2)
            g.baby(count=2)
            g.mend()
            g.face_front()
            self.assertEqual(len(first_cards), len(g.cards))
            for (pa, uva), cb in zip(first_cards, g.cards):
                self.assertTrue(np.array_equal(pa, cb['p']))
                self.assertTrue(np.array_equal(uva, cb['uv']))

            # face_front(): skip back card, flip backward-facing card beside neck to face forward.
            g.cards = []
            g.mend()
            back_p = np.zeros((6, 2, 3), dtype='d')
            neck_p = np.zeros((6, 2, 3), dtype='d')
            for r in range(6):
                for c in range(2):
                    back_p[r, c] = (c * 0.01, 0.14, 1.45 - r * 0.02)
                    neck_p[r, c] = (0.075 + c * 0.006, 0.005, 1.45 - r * 0.02)
            g.lay(back_p, np.tile([[[0.0, 1.0, 0.0]]], (6, 2, 1)), np.linspace(0.0, 1.0, 6), 'lock', hrg.LOCK, 1.0, placed=True)
            g.lay(neck_p, np.tile([[[0.0, 1.0, 0.0]]], (6, 2, 1)), np.linspace(0.0, 1.0, 6), 'lock', hrg.LOCK, 1.0, placed=True)
            back_before = g.cards[-2]['n'].copy()
            g.face_front()
            self.assertTrue(np.allclose(g.cards[-2]['n'], back_before))
            self.assertLess(float(g.cards[-1]['n'][..., 1].mean()), -0.3)

            # save() when hc.SURFACE is absent logs wait message and still writes valid groom.npz.
            orig_light = hrg.Groom.light

            def _mid_light(inst, size, p, n, cell=0.006, near=0.0015, far=0.009):
                return orig_light(inst, size, p, n, cell=cell, near=near, far=far)

            with _patch_hero_env(self.tmp, include_surface=False) as groom_path:
                buf = io.StringIO()
                with mock.patch.object(hrg.Groom, 'light', _mid_light), contextlib.redirect_stdout(buf):
                    g.save()
                self.assertIn('the roots wait for her body', buf.getvalue())
                self.assertTrue(groom_path.is_file())
                with np.load(groom_path) as out:
                    self.assertGreater(len(out['size']), 0)
                    self.assertTrue(np.all((out['uv'] >= 0.0) & (out['uv'] <= 1.0)))
        finally:
            g.cards, g.rng, g.loose = saved

    def test_hero_main_full_pipeline_with_surface(self):
        self.assertTrue(self.groom_path.is_file())
        self.assertIn('Roots:', self.main_log)
        self.assertIn('Groom:', self.main_log)
        data1 = self.main_data
        size = data1['size']
        self.assertGreater(len(size), 50)
        self.assertEqual(int(size.prod(axis=1).sum()), len(data1['p']))
        expected_tris = int((2 * (size[:, 0] - 1) * (size[:, 1] - 1)).sum())
        self.assertIn(f'{expected_tris} triangles', self.main_log)
        self.assertTrue(np.all(np.isin(size[:, 1], (2, 3))))
        self.assertTrue(np.all((data1['uv'] >= 0.0) & (data1['uv'] <= 1.0)))
        self.assertTrue(np.all((data1['light'] >= 0.0) & (data1['light'] <= 1.0)))
        self.assertTrue(np.all((data1['dye'] >= 0.0) & (data1['dye'] <= 1.0)))
        self.assertTrue(np.allclose(np.linalg.norm(data1['n'], axis=1), 1.0, atol=1e-4))
        self.assertEqual(set(data1['layer'].tolist()), {hrg.BASE, hrg.LOCK, hrg.FLY})
        # Placed mend card gets top priority rank 0.0 within BASE layer.
        base_ranks = data1['rank'][data1['layer'] == hrg.BASE]
        self.assertAlmostEqual(float(base_ranks.min()), 0.0)


if __name__ == '__main__':
    unittest.main()
