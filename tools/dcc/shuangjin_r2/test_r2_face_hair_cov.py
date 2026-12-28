"""Self-contained pure-Python headless tests for R2 face, hair and hero modules.

Covers all 7 pure-Python target modules with 100% synthetic in-memory and
TemporaryDirectory fixtures (zero Git LFS or repo asset reads):
- face_chart.py
- face_maps.py
- hair_atlas.py
- hair_chart.py
- hair_maps.py
- hero_maps.py
- hero_roots.py
"""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import runpy
import struct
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
import face_chart as fc  # noqa: E402
import face_maps  # noqa: E402
import hair_atlas  # noqa: E402
import hair_chart  # noqa: E402
import hair_groom  # noqa: E402
import hair_maps  # noqa: E402
import hair_mesh  # noqa: E402
import hero_core as hc  # noqa: E402
import hero_maps  # noqa: E402
import hero_marks as hm  # noqa: E402
import hero_roots  # noqa: E402


# ---------------------------------------------------------------------------
# Compact synthetic builders
# ---------------------------------------------------------------------------

def _pack_glb(doc: dict, bin_data: bytes) -> bytes:
    json_raw = json.dumps(doc, separators=(',', ':')).encode('utf-8')
    json_chunk = json_raw + b' ' * ((4 - len(json_raw) % 4) % 4)
    bin_chunk = bin_data + b'\x00' * ((4 - len(bin_data) % 4) % 4)
    total = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    return (
        struct.pack('<4sII', b'glTF', 2, total)
        + struct.pack('<I4s', len(json_chunk), b'JSON')
        + json_chunk
        + struct.pack('<I4s', len(bin_chunk), b'BIN\0')
        + bin_chunk
    )


def _write_pinned_body_glb(path: Path, stem: str) -> Path:
    """Write a two-primitive GLB (_Face + body) with shared vertices to test welding."""
    buf = bytearray()
    views: list[dict] = []
    accessors: list[dict] = []

    def add_acc(arr: np.ndarray, comp: int, kind: str) -> int:
        pad = (4 - len(buf) % 4) % 4
        buf.extend(b'\x00' * pad)
        raw = np.ascontiguousarray(arr).tobytes()
        views.append({'buffer': 0, 'byteOffset': len(buf), 'byteLength': len(raw)})
        buf.extend(raw)
        accessors.append({
            'bufferView': len(views) - 1,
            'componentType': comp,
            'count': int(len(arr)),
            'type': kind,
        })
        return len(accessors) - 1

    # Prim 0 (face) and Prim 1 (body) share the bottom two vertices for welding.
    pos0 = np.array([[0.0, 1.5, 0.1], [0.1, 1.5, 0.1], [0.1, 1.6, 0.1], [0.0, 1.6, 0.1]], dtype='<f4')
    pos1 = np.array([[0.0, 1.5, 0.1], [0.1, 1.5, 0.1], [0.1, 1.4, 0.1], [0.0, 1.4, 0.1]], dtype='<f4')
    uv0 = np.array([[0.1, 0.2], [0.9, 0.2], [0.9, 0.8], [0.1, 0.8]], dtype='<f4')
    uv1 = np.array([[0.2, 0.3], [0.8, 0.3], [0.8, 0.9], [0.2, 0.9]], dtype='<f4')
    idx0 = np.array([0, 1, 2, 0, 2, 3], dtype='<u2')
    idx1 = np.array([0, 1, 2, 0, 2, 3], dtype='<u4')

    doc = {
        'asset': {'version': '2.0'},
        'buffers': [{'byteLength': 0}],
        'bufferViews': views,
        'accessors': accessors,
        'materials': [{'name': 'M_SJ_Test_Face'}, {'name': 'M_SJ_Test'}],
        'meshes': [{
            'name': f'{stem}_Body',
            'primitives': [
                {
                    'attributes': {
                        'POSITION': add_acc(pos0, 5126, 'VEC3'),
                        'TEXCOORD_0': add_acc(uv0, 5126, 'VEC2'),
                    },
                    'indices': add_acc(idx0, 5123, 'SCALAR'),
                    'material': 0,
                },
                {
                    'attributes': {
                        'POSITION': add_acc(pos1, 5126, 'VEC3'),
                        'TEXCOORD_0': add_acc(uv1, 5126, 'VEC2'),
                    },
                    'indices': add_acc(idx1, 5125, 'SCALAR'),
                    'material': 1,
                },
            ],
        }],
    }
    doc['buffers'][0]['byteLength'] = len(buf)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_pack_glb(doc, bytes(buf)))
    return path


def _grid_tris(ny: int, nx: int, offset: int = 0) -> np.ndarray:
    grid = np.arange(ny * nx, dtype='i8').reshape(ny, nx) + offset
    a, b, c, d = grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]
    return np.concatenate([np.stack(f, axis=-1).reshape(-1, 3) for f in ((a, b, c), (a, c, d))])


def _make_face_head_and_maps(root: Path, p, *, size: int = 64, msk_size: int = 32) -> fc.Head:
    """Build a synthetic Head (face + throat/body + hidden fold) and matching working PNG maps."""
    nose = np.array([0.0, -0.10, 1.50], dtype='d')
    unit = p.height * fc.WINDOW / fc.UNITS

    def q_to_world(q: np.ndarray) -> np.ndarray:
        return np.stack((q[:, 0] - 128.0, q[:, 2], 128.0 - q[:, 1]), axis=-1) * unit + nose

    # Face grid: chart x,y in [45, 211] across 0.84*64=53.8 texels (~3.08 units/texel < 3.5 for folds())
    nx_f, ny_f = 15, 15
    gx, gy = np.meshgrid(np.linspace(45.0, 211.0, nx_f), np.linspace(45.0, 211.0, ny_f))
    gd = 20.0 + 0.0012 * ((gx - 128.0) ** 2 + (gy - 128.0) ** 2)
    q_face = np.stack((gx, gy, gd), axis=-1).reshape(-1, 3)
    uv_f = np.stack(((gx - 45.0) / 166.0 * 0.84 + 0.06, (211.0 - gy) / 166.0 * 0.84 + 0.06), axis=-1).reshape(-1, 2)
    tri_f = _grid_tris(ny_f, nx_f, 0)
    # Carve 1 quad inside eye 0 box (iy=2, ix=3: x in [80.6, 92.4], y in [68.7, 80.6]) into a recessed fold
    q_idx = 2 * (nx_f - 1) + 3
    n_quads = (ny_f - 1) * (nx_f - 1)
    keep_f = np.ones(len(tri_f), dtype=bool)
    keep_f[[q_idx, q_idx + n_quads]] = False
    tri_f = tri_f[keep_f]
    hole_ids = [2 * nx_f + 3, 2 * nx_f + 4, 3 * nx_f + 4, 3 * nx_f + 3]
    q_fold = q_face[hole_ids].copy()
    q_fold[:, 2] = 35.0
    uv_fold = uv_f[hole_ids].copy()
    q_cover = q_face[hole_ids].copy()
    q_cover[:, 2] = 22.0
    uv_cover = np.array([[0.92, 0.70], [0.96, 0.70], [0.96, 0.76], [0.92, 0.76]], dtype='d')
    off_fold = len(q_face)
    tri_fold = np.array([[0, 1, 2], [0, 2, 3]], dtype='i8') + off_fold
    off_cover = off_fold + len(q_fold)
    tri_cover = np.array([[0, 1, 2], [0, 2, 3]], dtype='i8') + off_cover

    # Body throat grid: chart x in [40, 216], y in [210, 390] + low torso below NECK=420
    nx_b, ny_b = 11, 11
    bx, by = np.meshgrid(np.linspace(40.0, 216.0, nx_b), np.linspace(210.0, 445.0, ny_b))
    bd = 42.0 + 0.0015 * (bx - 128.0) ** 2 + 0.05 * (by - 210.0)
    q_body = np.stack((bx, by, bd), axis=-1).reshape(-1, 3)
    uv_b = np.stack(((bx - 40.0) / 176.0 * 0.80 + 0.08, (445.0 - by) / 235.0 * 0.80 + 0.08), axis=-1).reshape(-1, 2)
    off_body = off_cover + len(q_cover)
    tri_body = _grid_tris(ny_b, nx_b, off_body)

    v = q_to_world(np.vstack((q_face, q_fold, q_cover, q_body)))
    tri = np.vstack((tri_f, tri_fold, tri_cover, tri_body))
    uv_all = np.vstack((uv_f, uv_fold, uv_cover, uv_b))
    uv_corners = uv_all[tri]
    face_mask = np.concatenate((
        np.ones(len(tri_f) + len(tri_fold) + len(tri_cover), dtype=bool),
        np.zeros(len(tri_body), dtype=bool),
    ))
    head = fc.Head(p, v, tri, uv_corners, face_mask, nose)

    # Write synthetic face (RGBA D, RGB N/ORM/MSK) and body (RGB) maps
    folder = root / 'maps' / p.key
    folder.mkdir(parents=True, exist_ok=True)
    # Face maps
    d_face = np.zeros((size, size, 4), dtype='u1')
    d_face[..., :3] = (186, 138, 114)
    d_face[..., 3] = 200
    # Paint dark cool eyes, bright cheek spot, and dark hidden fold inside hole UV
    d_face[int(size * 0.16):int(size * 0.32), int(size * 0.14):int(size * 0.38), :3] = (65, 85, 140)
    d_face[int(size * 0.16):int(size * 0.32), int(size * 0.60):int(size * 0.84), :3] = (65, 85, 140)
    d_face[int(size * 0.40):int(size * 0.55), int(size * 0.25):int(size * 0.40), :3] = (230, 195, 175)
    # Hole UV sits at u in [0.24, 0.30] -> cols 15..19, v in [0.72, 0.78] -> rows 14..18
    d_face[int(size * 0.22):int(size * 0.28), int(size * 0.24):int(size * 0.30), :3] = (15, 15, 15)
    n_face = np.full((size, size, 3), (128, 128, 255), dtype='u1')
    orm_face = np.full((size, size, 3), (240, 155, 25), dtype='u1')
    msk_face = np.full((msk_size, msk_size, 3), (245, 0, 0), dtype='u1')
    msk_face[int(msk_size * 0.18):int(msk_size * 0.36), int(msk_size * 0.22):int(msk_size * 0.45)] = (0, 240, 0)
    msk_face[int(msk_size * 0.18):int(msk_size * 0.36), int(msk_size * 0.55):int(msk_size * 0.78)] = (0, 240, 0)

    # Body maps (orange throat, dark collar line, ochre scarf patch)
    d_body = np.full((size, size, 3), (184, 136, 112), dtype='u1')
    d_body[int(size * 0.20):int(size * 0.65), :] = (218, 108, 42)
    d_body[int(size * 0.52):int(size * 0.56), :] = (82, 42, 16)
    d_body[int(size * 0.65):int(size * 0.82), :int(size * 0.40)] = (195, 165, 55)
    d_body[int(size * 0.82):, :] = (50, 52, 56)
    n_body = np.full((size, size, 3), (128, 128, 255), dtype='u1')
    orm_body = np.full((size, size, 3), (238, 162, 0), dtype='u1')
    msk_body = np.full((msk_size, msk_size, 3), (180, 0, 0), dtype='u1')
    msk_body[int(msk_size * 0.20):int(msk_size * 0.55), :] = (80, 0, 0)
    msk_body[int(msk_size * 0.55):int(msk_size * 0.65), :] = (16, 0, 0)
    msk_body[int(msk_size * 0.65):int(msk_size * 0.82), :int(msk_size * 0.40)] = (160, 0, 0)
    msk_body[int(msk_size * 0.82):, :] = (0, 0, 0)

    for suffix, imgs in (
        ('_Face', {'D': d_face, 'N': n_face, 'ORM': orm_face, 'MSK': msk_face}),
        ('', {'D': d_body, 'N': n_body, 'ORM': orm_body, 'MSK': msk_body}),
    ):
        for tag, arr in imgs.items():
            Image.fromarray(arr).save(folder / f'T_SJ2_{p.key}{suffix}_{tag}.png')
    return head


def _make_hair_fixture(root: Path, p, *, size: int = 64) -> tuple[Path, Path, dict]:
    """Create synthetic hair_mesh NPZ, groom NPZ, and pinned + working maps for hair_chart/hair_maps."""
    # Spherical cap mesh around front/top/sides of head in mm from nose (+X left, +Y back, +Z up)
    nx, nz = 12, 12
    xs = np.linspace(-60.0, 60.0, nx)
    zs = np.linspace(-45.0, 95.0, nz)
    gx, gz = np.meshgrid(xs, zs)
    gy = 12.0 + 0.004 * (gx ** 2) + 0.002 * ((gz - 15.0) ** 2)
    v = np.stack((gx, gy, gz), axis=-1).reshape(-1, 3).astype('f')
    tri = _grid_tris(nz, nx, 0).astype('i')
    # Ensure front triangles face -Y (outward)
    pts = v[tri]
    if np.cross(pts[:, 1] - pts[:, 0], pts[:, 2] - pts[:, 0])[:, 1].mean() > 0.0:
        tri = tri[:, ::-1]

    # Split top/sides to body slot (0) and lower front face to face slot (1)
    tri_mid = v[tri].mean(axis=1)
    slot = (tri_mid[:, 2] < 38.0).astype('b')

    # Map each slot to its own clean sub-region of UV [0.06, 0.94] so islands don't overlap
    u_v = (gx.ravel() + 60.0) / 120.0 * 0.82 + 0.08
    v_v = (gz.ravel() + 45.0) / 140.0 * 0.82 + 0.08
    uv = np.stack((u_v, v_v), axis=-1)[tri].astype('f')

    # Small gear piece (hat rim / ornament) above head facing front (-Y)
    gear_v = np.array([
        [-30.0, 10.0, 96.0], [30.0, 10.0, 96.0], [30.0, 16.0, 106.0], [-30.0, 16.0, 106.0],
    ], dtype='f')
    gear_tri = np.array([[0, 1, 2], [0, 2, 3]], dtype='i')

    mesh_path = root / 'hair_mesh' / f'{p.i:02d}.npz'
    mesh_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        mesh_path,
        nose=np.array([0.0, -0.1, 1.5], dtype='d'),
        height=np.array(p.height, dtype='d'),
        v=v,
        tri=tri,
        uv=uv,
        slot=slot,
        gear_v=gear_v,
        gear_tri=gear_tri,
    )

    # Synthetic textures in both working MAPS and PINNED_STAGE
    work_dir = root / 'maps' / p.key
    pin_dir = root / 'pinned' / 'Textures' / p.key
    work_dir.mkdir(parents=True, exist_ok=True)
    pin_dir.mkdir(parents=True, exist_ok=True)
    for is_face, suf in ((False, ''), (True, '_Face')):
        d_work = np.full((size, size, 3), (192, 148, 122), dtype='u1')
        msk_work = np.full((size, size, 3), (240, 0, 0), dtype='u1')
        if not is_face:
            # Top strip is cloth/hat (MSK=0, dark neutral); upper-right side has dark grey stray hair paint
            d_work[:int(size * 0.22), :] = (48, 50, 52)
            msk_work[:int(size * 0.22), :] = (0, 0, 0)
            d_work[int(size * 0.35):int(size * 0.62), int(size * 0.65):] = (72, 74, 75)
        else:
            # Stray grey smudge on right cheek near lump
            d_work[int(size * 0.30):int(size * 0.55), int(size * 0.62):] = (68, 70, 72)
        d_pin = np.clip(d_work.astype('i') - 15, 0, 255).astype('u1')
        d_pin_rgba = np.dstack((d_pin, np.full((size, size), 255, dtype='u1')))
        n_img = np.full((size, size, 3), (138, 118, 240), dtype='u1')
        orm_img = np.full((size, size, 3), (240, 140, 10), dtype='u1')
        for tag, w_arr, p_arr in (
            ('D', d_work, d_pin_rgba),
            ('N', n_img, n_img),
            ('ORM', orm_img, orm_img),
            ('MSK', msk_work, msk_work),
        ):
            Image.fromarray(w_arr).save(work_dir / f'T_SJ2_{p.key}{suf}_{tag}.png')
            Image.fromarray(p_arr).save(pin_dir / f'T_SJ_{p.key}{suf}_{tag}.png')

    # Synthetic groom NPZ: region 1 = crown mass (z in [58, 82]), region 2 = side_lock lump (x > 34, z in [12, 48])
    region = np.zeros(len(v), dtype='b')
    crown = (v[:, 2] >= 58.0) & (v[:, 2] <= 82.0) & (np.abs(v[:, 0]) <= 36.0)
    lump = (v[:, 0] >= 36.0) & (v[:, 2] >= 12.0) & (v[:, 2] <= 48.0)
    region[crown] = 1
    region[lump & ~crown] = 2
    cover = np.where(region == 1, 0.9, np.where(region == 2, 0.0, 0.0)).astype('f')

    groom_path = root / 'groom' / f'{p.i:02d}.npz'
    groom_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        groom_path,
        old=v.astype('f'),
        new=v.astype('f'),
        region=region,
        cover=cover,
        names=np.array(['crown', 'side_lock']),
    )

    spec = {
        'dye': '3a2a20',
        'scalp': 0.32,
        'masses': [{'name': 'crown', 'blend': 12.0, 'dye': '241812'}],
        'lumps': [{'name': 'side_lock', 'keep': 0.0}],
        'brows': [
            {'line': [[10.0, 26.0, 6.0], [36.0, 28.0, 5.0]]},
            {'kind': 'whisker', 'line': [[-15.0, -20.0, 4.0], [15.0, -20.0, 4.0]]},
        ],
        'mend': [
            {'ball': [20.0, 18.0, -5.0, 14.0]},
            {'ball': [-20.0, 18.0, 0.0, 12.0], 'all': True},
        ],
        'guard': [{'ball': [-35.0, 18.0, 15.0, 10.0]}],
    }
    return mesh_path, groom_path, spec


def _make_hero_fixture(root: Path, *, size: int = 64) -> tuple[dict, dict]:
    """Create compact synthetic Hua Yan body dump, hair_part NPZ, pinned maps, and skin settings."""
    unit = hm.PERSON.height * fc.WINDOW / fc.UNITS

    def q_to_world(q: np.ndarray) -> np.ndarray:
        return np.stack((q[:, 0] - 128.0, q[:, 2], 128.0 - q[:, 1]), axis=-1) * unit + hm.NOSE

    # 1) Face + forehead patch: UV in [0.50, 0.80] x [0.55, 0.80] covering hm.EYES + brow box
    nu_f, nv_f = 14, 14
    u_f, v_f = np.meshgrid(np.linspace(0.50, 0.79, nu_f), np.linspace(0.55, 0.80, nv_f))
    cx = 128.0 + (0.678 - v_f) * 800.0
    cy = 72.0 + (0.689 - u_f) * 700.0
    cd = np.full_like(cx, 15.0)
    pts_face = q_to_world(np.stack((cx, cy, cd), axis=-1).reshape(-1, 3))
    uv_face = np.stack((u_f, v_f), axis=-1).reshape(-1, 2)
    tri_face = _grid_tris(nv_f, nu_f, 0)

    # 2) Bare shoulder/chest + strap/cord patch: UV in [0.04, 0.46] x [0.04, 0.94] (~1500 texels)
    nx_s, nz_s = 15, 13
    sx, sz = np.meshgrid(np.linspace(-0.085, 0.085, nx_s), np.linspace(1.31, 1.41, nz_s))
    sy = np.full_like(sx, -0.015)
    # Raised halter strap ridge near x in [0.055, 0.075], z in [1.34, 1.375]
    ridge = (sx > 0.052) & (sx < 0.078) & (sz > 1.34) & (sz < 1.378)
    sy = np.where(ridge, -0.019, sy)
    pts_chest = np.stack((sx, sy, sz), axis=-1).reshape(-1, 3)
    su = (sx - (-0.085)) / 0.170 * 0.40 + 0.05
    sv = (sz - 1.31) / 0.100 * 0.88 + 0.05
    uv_chest = np.stack((su, sv), axis=-1).reshape(-1, 2)
    off_chest = len(pts_face)
    tri_chest = _grid_tris(nz_s, nx_s, off_chest)

    # 3) Small gold ornament triangle, back coiffure (HAIR) triangle, and duplicate-UV shared triangle
    extra_pts = np.array([
        [0.06, 0.05, 1.54], [0.08, 0.05, 1.54], [0.07, 0.05, 1.56],
        [-0.06, 0.05, 1.54], [-0.04, 0.05, 1.54], [-0.05, 0.05, 1.56],
        [0.01, 0.09, 1.35], [0.02, 0.09, 1.35], [0.015, 0.09, 1.36],
    ], dtype='d')
    extra_uv = np.array([
        [0.86, 0.10], [0.94, 0.10], [0.90, 0.18],
        [0.86, 0.24], [0.94, 0.24], [0.90, 0.32],
        [0.06, 0.06], [0.10, 0.06], [0.08, 0.10],  # overlaps chest UV >5 mm away -> shared=True
    ], dtype='d')
    off_ex = off_chest + len(pts_chest)
    tri_ex = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8]], dtype='i8') + off_ex

    body_v = np.vstack((pts_face, pts_chest, extra_pts)).astype('f')
    body_tri = np.vstack((tri_face, tri_chest, tri_ex)).astype('i8')
    all_uv = np.vstack((uv_face, uv_chest, extra_uv))
    body_uv = all_uv[body_tri].astype('f')
    body_slot = np.zeros(len(body_tri), dtype='i8')
    old_slot = np.full(len(body_tri), hc.SKIN, dtype='i8')
    old_slot[-3] = hc.GOLD
    old_slot[-2] = hc.HAIR

    dump = {
        'body_v': body_v,
        'body_tri': body_tri,
        'body_uv': body_uv,
        'body_slot': body_slot,
        'old_slot': old_slot,
    }
    hero_dir = root / 'hero'
    hero_dir.mkdir(parents=True, exist_ok=True)
    np.savez(hero_dir / 'source.npz', **dump)
    np.savez(hero_dir / 'hair_part.npz', hair=np.array([len(body_tri) - 2], dtype='i8'))

    # Synthetic pinned body maps (64x64)
    pin_dir = root / 'pinned_hero'
    pin_dir.mkdir(parents=True, exist_ok=True)
    d_img = np.full((size, size, 3), (202, 160, 130), dtype='u1')
    # Dark stain on chest center (u ~ 0.23..0.27 -> sx ~ -8..+8mm, row ~ 32..38 -> sv ~ 0.41..0.50 -> sz ~ 1351..1361mm)
    d_img[int(size * 0.50):int(size * 0.58), int(size * 0.23):int(size * 0.28)] = (95, 70, 62)
    # Dark liner and eyeshadow on face eyes
    d_img[int(size * 0.22):int(size * 0.35), int(size * 0.64):int(size * 0.72)] = (35, 28, 32)
    n_img = np.full((size, size, 3), (140, 118, 240), dtype='u1')
    orm_img = np.full((size, size, 3), (242, 130, 0), dtype='u1')
    msk_img = np.full((size, size, 3), (210, 0, 0), dtype='u1')
    # Metallic halter strap spot (u ~ 0.38..0.44 -> cols 24..28, v ~ 0.35..0.60 -> rows 25..42)
    orm_img[int(size * 0.35):int(size * 0.60), int(size * 0.38):int(size * 0.44), 2] = 200
    # Wet eye mask on face
    msk_img[int(size * 0.20):int(size * 0.42), int(size * 0.62):int(size * 0.74), 1] = 220

    for tag, arr in (('D', d_img), ('N', n_img), ('ORM', orm_img), ('MSK', msk_img)):
        Image.fromarray(arr).save(pin_dir / f'T_HuaYan_Body_{tag}.png')

    settings = {
        'mend': [
            {
                'at': [0.0, 1355.0],
                'radius': [12.0, 10.0],
                'wide': 26.0,
                'soft': 0.35,
                'from': [-45.0, 45.0],
                'keep': 0.0,
            },
            {
                'at': [[-15.0, 1375.0], [-5.0, 1375.0]],
                'radius': [4.0, 4.0],
                'wide': 24.0,
                'keep': 0.4,
                'flat': False,
                'gold': True,
            },
        ],
        'powder': [
            {'at': [84.0, 72.0, 18.0, 10.0], 'turn': 10.0, 'ink': 55.0, 'sigma': 1.5},
            {'at': [172.0, 72.0, 18.0, 10.0], 'ink': 0.0, 'sigma': 1.5, 'amount': 0.8},
        ],
        'smoke': 0.35,
    }
    return dump, settings


def _make_closed_ellipsoid(
    center=(0.0, 0.0, 1.46),
    radii=(0.09, 0.09, 0.14),
    n_az: int = 16,
    n_el: int = 10,
) -> tuple[np.ndarray, np.ndarray]:
    """Watertight outward-oriented closed ellipsoid spanning z in [1.32, 1.60]."""
    c = np.asarray(center, dtype='d')
    r = np.asarray(radii, dtype='d')
    el = np.linspace(0.18, np.pi - 0.18, n_el)
    az = np.linspace(0.0, 2.0 * np.pi, n_az, endpoint=False)
    ag, eg = np.meshgrid(az, el)
    ring_pts = np.stack((np.sin(eg) * np.cos(ag), np.sin(eg) * np.sin(ag), np.cos(eg)), axis=-1)
    verts = np.vstack((
        c + np.array([0.0, 0.0, r[2]]),
        (ring_pts * r + c).reshape(-1, 3),
        c + np.array([0.0, 0.0, -r[2]]),
    ))
    north, south = 0, len(verts) - 1
    idx = np.arange(n_el * n_az, dtype='i8').reshape(n_el, n_az) + 1
    nxt = np.roll(idx, -1, axis=1)
    tris: list[np.ndarray] = []
    # Top cap
    tris.append(np.stack((np.full(n_az, north), idx[0], nxt[0]), axis=-1))
    # Middle bands
    a, b, d, e = idx[:-1].ravel(), nxt[:-1].ravel(), idx[1:].ravel(), nxt[1:].ravel()
    tris.append(np.stack((a, d, b), axis=-1))
    tris.append(np.stack((b, d, e), axis=-1))
    # Bottom cap
    tris.append(np.stack((np.full(n_az, south), nxt[-1], idx[-1]), axis=-1))
    tri = np.vstack(tris)
    p = verts[tri]
    mid = p.mean(axis=1) - c
    flip = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * mid).sum(axis=1) < 0.0
    tri[flip] = tri[flip, ::-1]
    return verts, tri


def _make_card(
    p_rows: np.ndarray,
    *,
    width: float = 0.008,
    root_v: float = 0.98,
    tip_v: float = 0.10,
) -> dict:
    """Build a 2-rail hair card dict from centerline row positions (N, 3)."""
    p_rows = np.asarray(p_rows, dtype='d')
    n_rows = len(p_rows)
    side = np.array([width * 0.5, 0.0, 0.0], dtype='d')
    p = np.stack((p_rows - side, p_rows + side), axis=1)
    n = np.tile(np.array([0.0, -1.0, 0.0], dtype='d'), (n_rows, 2, 1))
    vs = np.linspace(root_v, tip_v, n_rows)
    uv = np.stack(np.broadcast_arrays(np.array([0.1, 0.2])[None, :], vs[:, None]), axis=-1)
    light = np.ones((n_rows, 2, 3), dtype='d')
    return {'p': p, 'n': n, 'uv': uv, 'light': light}


# ===========================================================================
# 1. face_chart.py
# ===========================================================================

class TestFaceChart(unittest.TestCase):
    def test_table_head_transforms_origin_and_turned(self):
        traces = fc.table('brows', 'TRACES')
        self.assertIn(1, traces)
        self.assertEqual(fc.SIDES, ('Right', 'Left'))

        p = core.person(1)
        nose = np.array([0.02, -0.11, 1.52], dtype='d')
        head = fc.Head(p, np.zeros((3, 3)), np.array([[0, 1, 2]]), np.zeros((1, 3, 2)), np.array([True]), nose)
        self.assertAlmostEqual(head.unit, p.height * fc.WINDOW / fc.UNITS, places=10)

        # Nose maps to chart origin (128, 128, 0)
        np.testing.assert_allclose(head.to_chart(nose), [128.0, 128.0, 0.0], atol=1e-9)
        pts = np.array([[0.05, -0.09, 1.55], [-0.01, -0.08, 1.48], nose], dtype='d')
        q = head.to_chart(pts)
        # +X world -> +X chart, +Z world -> -Y chart, +Y world -> +depth chart
        self.assertGreater(q[0, 0], 128.0)
        self.assertLess(q[0, 1], 128.0)
        self.assertGreater(q[0, 2], 0.0)
        np.testing.assert_allclose(head.to_world(q), pts, atol=1e-12)

        # origin() scales vertices by 1/height into Figure and multiplies nose back by height
        captured = {}

        class _FakeFigure:
            def __init__(self, person, norm_v):
                captured['person'] = person
                captured['norm_v'] = norm_v
                self.nose = np.array([0.0, -0.06, 0.85], dtype='d')

        with mock.patch.object(fc, 'Figure', _FakeFigure):
            got = fc.origin(p, pts)
        self.assertIs(captured['person'], p)
        np.testing.assert_allclose(captured['norm_v'], pts / p.height, atol=1e-12)
        np.testing.assert_allclose(got, np.array([0.0, -0.06, 0.85]) * p.height, atol=1e-12)

        # turned() rotates around (128, *, 90) preserving Y and radial distance
        q0 = np.array([[158.0, 100.0, 90.0], [128.0, 110.0, 60.0]], dtype='d')
        np.testing.assert_allclose(fc.turned(q0, 0.0), q0, atol=1e-12)
        q90 = fc.turned(q0, 90.0)
        np.testing.assert_allclose(q90[:, 1], q0[:, 1], atol=1e-12)
        np.testing.assert_allclose(q90[0], [128.0, 100.0, 60.0], atol=1e-9)
        np.testing.assert_allclose(fc.turned(q90, -90.0), q0, atol=1e-9)

    def test_raster_sample_pinned_and_front(self):
        # Empty / out-of-bounds triangles hit the empty batch guard
        empty_hits = list(fc.raster(np.array([[[-5.0, -5.0], [-2.0, -5.0], [-5.0, -2.0]]]), (16, 20)))
        self.assertEqual(empty_hits, [])

        # Degenerate zero-area + normal triangle on non-square shape
        tris = np.array([
            [[2.0, 2.0], [12.0, 2.0], [2.0, 12.0]],
            [[4.0, 4.0], [8.0, 8.0], [12.0, 12.0]],  # collinear -> det=0
        ], dtype='d')
        batches = list(fc.raster(tris, (16, 20)))
        self.assertEqual(len(batches), 1)
        j, r, c, w = batches[0]
        self.assertTrue(np.all(j == 0))
        np.testing.assert_allclose(w.sum(axis=1), 1.0, atol=1e-5)
        self.assertTrue(np.all(w >= -1e-4) and np.all(w <= 1.0001))
        recon = np.einsum('ijk,ij->ik', tris[j], w)
        np.testing.assert_allclose(recon[:, 0], c, atol=1e-5)
        np.testing.assert_allclose(recon[:, 1], r, atol=1e-5)

        # Bilinear sample on 2D and 3D images with clamping (h - 1.001)
        img2 = np.array([[0.0, 10.0], [20.0, 30.0]], dtype='d')
        self.assertAlmostEqual(float(fc.sample(img2, np.array([0.5]), np.array([0.5]))[0]), 15.0, places=5)
        self.assertAlmostEqual(float(fc.sample(img2, np.array([-4.0]), np.array([9.0]))[0]), 20.0 * 0.999, places=4)
        img3 = np.stack((img2, img2 * 2.0, img2 + 5.0), axis=-1)
        np.testing.assert_allclose(fc.sample(img3, np.array([0.5]), np.array([0.5]))[0], [15.0, 30.0, 20.0], atol=1e-4)

        # pinned() parses GLB, swaps Y/Z, flips UV V, welds vertices, tags _Face
        p = core.person(1)
        with tempfile.TemporaryDirectory() as td:
            stage = Path(td)
            _write_pinned_body_glb(stage / 'GLB' / f'{p.stem}.glb', p.stem)
            with mock.patch.object(core, 'PINNED_STAGE', stage), mock.patch.object(
                fc, 'origin', return_value=np.array([0.05, -0.1, 1.5], dtype='d')
            ):
                head = fc.pinned(p)
        self.assertEqual(len(head.v), 6)  # 8 raw vertices welded to 6 unique
        self.assertEqual(head.tri.shape, (4, 3))
        self.assertEqual(head.face.tolist(), [True, True, False, False])
        # glTF (x, y, z) -> Blender (x, -z, y): z=0.1 -> Blender y=-0.1
        np.testing.assert_allclose(head.v[:, 1], -0.1, atol=1e-6)
        self.assertAlmostEqual(float(head.uv[0, 0, 1]), 0.8, places=5)  # 1 - 0.2

        # front() z-buffer selects frontmost triangle and distinguishes face vs body maps
        nose = np.array([0.0, -0.1, 1.5], dtype='d')
        head_f = fc.Head(p, np.zeros((1, 3)), np.zeros((1, 3), 'i8'), np.zeros((1, 3, 2)), np.array([True]), nose)
        q_pts = np.array([
            [30.0, 30.0, 40.0], [220.0, 30.0, 40.0], [128.0, 220.0, 40.0],  # back face tri
            [60.0, 60.0, 15.0], [190.0, 60.0, 15.0], [128.0, 180.0, 15.0],  # front body tri occluding center
        ], dtype='d')
        head_f = fc.Head(
            p,
            head_f.to_world(q_pts),
            np.array([[0, 1, 2], [3, 4, 5]], dtype='i8'),
            np.array([[[0.1, 0.1], [0.9, 0.1], [0.5, 0.9]], [[0.1, 0.1], [0.9, 0.1], [0.5, 0.9]]], dtype='d'),
            np.array([True, False]),
            nose,
        )
        face_img = np.full((16, 16, 3), (200.0, 40.0, 30.0), dtype='f')
        body_img = np.full((16, 16, 3), (30.0, 180.0, 60.0), dtype='f')
        out, depth, owner = fc.front(head_f, (face_img, body_img), size=32, turn=0.0)
        self.assertEqual(int(owner[14, 16]), 1)  # center occluded by nearer body tri
        np.testing.assert_allclose(out[14, 16], [30.0, 180.0, 60.0], atol=1.0)
        self.assertAlmostEqual(float(depth[14, 16]), 15.0, delta=0.5)
        self.assertEqual(int(owner[6, 16]), 0)  # upper edge shows face tri
        np.testing.assert_allclose(out[6, 16], [200.0, 40.0, 30.0], atol=1.0)
        self.assertEqual(int(owner[0, 0]), -1)
        self.assertGreater(float(depth[0, 0]), 1e8)


# ===========================================================================
# 2. face_maps.py
# ===========================================================================

class TestFaceMaps(unittest.TestCase):
    def test_sheet_edits_and_save(self):
        p = core.person(1)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            head = _make_face_head_and_maps(root, p, size=64, msk_size=32)
            with mock.patch.object(core, 'MAPS', root / 'maps'):
                face = face_maps.Sheet(p, head, True)
                body = face_maps.Sheet(p, head, False)
                # Body sheet filters out triangles below NECK=420
                self.assertLess(len(body.q), int((~head.face).sum()))
                self.assertIsNotNone(face.extra['D'])
                self.assertIsNone(face.extra['N'])
                self.assertGreater(float(face.skin('D').mean()), 0.5)

                chart, depth, _ = face_maps.view(head, face, body, tag='D', size=64)
                cheek = face_maps.cheek_tone(p, chart, depth)
                self.assertGreater(float(cheek[0]), float(cheek[2]))

                # lay() writes delta to visible front texels and leaves occluded fold texels untouched
                r_d, c_d, q_d = face.texels('D')
                behind = q_d[:, 2] - fc.sample(depth, *(q_d[:, :2] * (len(depth) / fc.UNITS) - 0.5).T)
                occluded = behind > 5.0
                visible = np.abs(behind) < 0.5
                self.assertTrue(occluded.any() and visible.any())
                before_d = face.maps['D'].copy()
                face_maps.lay(face, 'D', chart + 10.0, chart, depth, turn=0.0)
                diff = face.maps['D'] - before_d
                self.assertGreater(float(diff[r_d[visible], c_d[visible]].mean()), 8.0)
                self.assertLess(float(np.abs(diff[r_d[occluded], c_d[occluded]]).max()), 1e-4)

                # folds() carries nearby seen paint into the recessed fold texels (scaled reach for 64px)
                face_before_fold = face.maps['D'].copy()
                face_maps.folds(p.i, face, depth, reach=180)
                fold_delta = np.abs(face.maps['D'] - face_before_fold)
                self.assertGreater(float(fold_delta[r_d[occluded], c_d[occluded]].max()), 15.0)
                body_d0 = body.maps['D'].copy()
                face_maps.folds(p.i, body, depth)
                np.testing.assert_array_equal(body.maps['D'], body_d0)

                # tone() shifts warm skin above y=300; throat() calms orange throat & fixes neck MSK
                face_d_pre = face.maps['D'].copy()
                face_maps.tone(face, np.array([1.06, 1.0, 0.94], dtype='f'))
                self.assertGreater(float(face.maps['D'][..., 0].mean()), float(face_d_pre[..., 0].mean()))
                body_d_pre, body_msk_pre = body.maps['D'].copy(), body.maps['MSK'].copy()
                face_maps.throat(body, cheek, amount=0.9, collar=0.8)
                pre_orange = float((body_d_pre[16:36, 20:44, 0] - body_d_pre[16:36, 20:44, 2]).mean())
                post_orange = float((body.maps['D'][16:36, 20:44, 0] - body.maps['D'][16:36, 20:44, 2]).mean())
                self.assertLess(post_orange, pre_orange)
                self.assertGreater(float(body.maps['MSK'][8:16, 16:24, 0].mean()), float(body_msk_pre[8:16, 16:24, 0].mean()))
                self.assertLess(float(body.maps['MSK'][21:25, 4:11, 0].mean()), float(body_msk_pre[21:25, 4:11, 0].mean()))

                # open_eyes() flattens normal Z>0.5, lowers roughness & metallic; relief() spares D
                face_maps.open_eyes(p.i, face, chart)
                self.assertLess(float(face.maps['ORM'][..., 1].min()), 140.0)
                self.assertEqual(float(face.maps['ORM'][..., 2].min()), 0.0)
                self.assertAlmostEqual(float(face_maps.ripple((32, 32), 42, 1.2).std()), 1.0, places=5)
                d_before_rel, n_before_rel = face.maps['D'].copy(), face.maps['N'].copy()
                face_maps.relief(p, face, {'pores': 1.2})
                np.testing.assert_array_equal(face.maps['D'], d_before_rel)
                self.assertGreater(float(np.abs(face.maps['N'] - n_before_rel).max()), 0.5)
                self.assertGreater(float((face.maps['N'] / 127.5 - 1.0)[..., 2].min()), 0.5)

                # save() writes modified maps with padding & RGBA alpha=255, skips unchanged maps
                face.maps['ORM'][:] = face.before['ORM']
                orm_path = core.map_path(p, 'ORM', True)
                orm_mtime = orm_path.stat().st_mtime_ns
                face.save()
                self.assertEqual(orm_path.stat().st_mtime_ns, orm_mtime)
                with Image.open(core.map_path(p, 'D', True)) as saved_d:
                    arr = np.asarray(saved_d)
                    self.assertEqual(arr.shape, (64, 64, 4))
                    self.assertEqual(int(arr[3, 32, 3]), 255)

    def test_bake_pipeline(self):
        p = core.person(1)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            head = _make_face_head_and_maps(root, p, size=64, msk_size=32)
            orig_view = face_maps.view

            def small_view(h, f, b, tag='D', size=64, turn=0.0):
                return orig_view(h, f, b, tag, min(size, 64), turn)

            bake_settings = {
                'marks': [
                    {'do': 'dull', 'at': [90.0, 120.0, 20.0, 15.0], 'amount': 0.8, 'view': 0.0},
                    {'do': 'flat', 'at': [128.0, 128.0, 24.0, 24.0], 'amount': 0.7, 'view': 0.0},
                    {'do': 'skin', 'at': [165.0, 120.0, 18.0, 18.0], 'view': 0.0},
                    {'do': 'dull', 'at': [120.0, 120.0, 16.0, 16.0], 'view': 25.0},
                ],
                'tone': [1.03, 1.0, 0.97],
                'throat': 0.7,
                'collar': 0.4,
                'pores': 0.9,
            }
            shared_called = []
            with mock.patch.object(core, 'MAPS', root / 'maps'), \
                    mock.patch.object(core, 'settings', return_value=bake_settings), \
                    mock.patch.object(fc, 'pinned', return_value=head), \
                    mock.patch.object(face_maps, 'view', side_effect=small_view), \
                    mock.patch.object(face_maps, 'shared', side_effect=lambda: shared_called.append(True)):
                face_maps.bake(p)
                with Image.open(core.map_path(p, 'N', True)) as out_n:
                    self.assertGreater(float(np.asarray(out_n)[..., 2].min()), 191.0)
            self.assertEqual(shared_called, [True])

    def test_shared_atlases_and_caching(self):
        with tempfile.TemporaryDirectory() as td:
            maps_dir = Path(td)
            orig_defaults = (
                face_maps.eye_atlas.__defaults__,
                face_maps.lash_atlas.__defaults__,
                face_maps.mouth_atlas.__defaults__,
            )
            try:
                face_maps.eye_atlas.__defaults__ = (64,)
                face_maps.lash_atlas.__defaults__ = (64, 32)
                face_maps.mouth_atlas.__defaults__ = (32,)
                with mock.patch.object(core, 'MAPS', maps_dir):
                    face_maps.shared(force=True)
                    expected = ('T_SJ2_Eye_D.png', 'T_SJ2_Lash_DA.png', 'T_SJ2_Mouth_D.png', 'T_SJ2_Mouth_ORM.png')
                    mtimes = {}
                    for name in expected:
                        path = maps_dir / name
                        self.assertTrue(path.is_file(), f'Missing {name}')
                        mtimes[name] = path.stat().st_mtime_ns
                    # Second call without force skips regeneration (files newer than module mtime)
                    face_maps.shared(force=False)
                    for name in expected:
                        self.assertEqual((maps_dir / name).stat().st_mtime_ns, mtimes[name])
            finally:
                face_maps.eye_atlas.__defaults__ = orig_defaults[0]
                face_maps.lash_atlas.__defaults__ = orig_defaults[1]
                face_maps.mouth_atlas.__defaults__ = orig_defaults[2]

            # Validate Eye_D: sclera (top) brighter than iris pupil centers (bottom), caruncle pink at center
            with Image.open(maps_dir / 'T_SJ2_Eye_D.png') as im:
                eye = np.asarray(im, dtype='f')
            self.assertEqual(eye.shape, (64, 64, 3))
            self.assertGreater(float(eye[:32, :, :].mean()), float(eye[32:, :, :].mean()))
            self.assertGreater(float(eye[32, 32, 0]), float(eye[32, 32, 2]) + 20.0)
            self.assertGreater(float(eye.std()), 15.0)

            # Validate Lash_DA: dark RGB (30,21,17), alpha has both opaque clumps and transparent gaps
            with Image.open(maps_dir / 'T_SJ2_Lash_DA.png') as im:
                lash = np.asarray(im)
            self.assertEqual(lash.shape, (32, 64, 4))
            np.testing.assert_array_equal(lash[0, 0, :3], [30, 21, 17])
            self.assertEqual(int(lash[..., 3].min()), 0)
            self.assertGreater(int(lash[..., 3].max()), 200)

            # Validate Mouth_D & Mouth_ORM: enamel top-left brighter & smoother than tongue bottom-left
            with Image.open(maps_dir / 'T_SJ2_Mouth_D.png') as im:
                md = np.asarray(im, dtype='f')
            with Image.open(maps_dir / 'T_SJ2_Mouth_ORM.png') as im:
                morm = np.asarray(im, dtype='f')
            self.assertGreater(float(md[:16, :16].mean()), float(md[16:, 16:].mean()))
            self.assertTrue(np.all(morm[..., 0] == 255.0))
            self.assertTrue(np.all(morm[..., 2] == 0.0))
            self.assertLess(float(morm[:16, :16, 1].mean()), float(morm[16:, :16, 1].mean()))


# ===========================================================================
# 3. hair_atlas.py
# ===========================================================================

class TestHairAtlas(unittest.TestCase):
    def test_lanes_ease_draw_and_main(self):
        # Verify production 4096 lane geometry: non-overlapping, valid UV bounds, root_v > tip_v
        self.assertEqual(float(hair_atlas.ease(-1.0)), 0.0)
        self.assertEqual(float(hair_atlas.ease(0.5)), 0.5)
        self.assertEqual(float(hair_atlas.ease(2.0)), 1.0)
        for kind, (n, *_rest) in hair_atlas.LAYOUT.items():
            rects = hair_atlas.lanes(kind)
            self.assertEqual(len(rects), n)
            for left, right, root_v, tip_v in rects:
                self.assertGreater(left, 0.0)
                self.assertLess(right, 1.0)
                self.assertLess(left, right)
                self.assertGreater(root_v, tip_v)
                self.assertGreater(tip_v, 0.0)
                self.assertLess(root_v, 1.0)

        # Scaled-down layout covering ALL 8 lane kinds (w=28 keeps room = 0.5*28 - 9 = 5 > 0)
        small_layout = {
            'base': (1, 0, 0, 28, 32), 'lock': (1, 28, 0, 28, 32),
            'fly': (1, 56, 0, 28, 32), 'wire': (1, 84, 0, 28, 32),
            'beard': (1, 0, 32, 28, 32), 'lip': (1, 28, 32, 28, 32),
            'baby': (1, 56, 32, 28, 32), 'brow': (1, 84, 32, 28, 32),
        }
        with tempfile.TemporaryDirectory() as td:
            maps_dir = Path(td)
            buf = io.StringIO()
            with mock.patch.object(hair_atlas, 'SIZE', 128), \
                    mock.patch.object(hair_atlas, 'LAYOUT', small_layout), \
                    mock.patch.object(core, 'MAPS', maps_dir), \
                    contextlib.redirect_stdout(buf):
                hair_atlas.main()

            self.assertIn('mean cover', buf.getvalue())
            with Image.open(maps_dir / 'T_SJ2_Hair_DA.png') as im:
                da = np.asarray(im)
            with Image.open(maps_dir / 'T_SJ2_Hair_HRT.png') as im:
                hrt = np.asarray(im)
            with Image.open(maps_dir / 'T_SJ2_Hair_FLOW.png') as im:
                flow = np.asarray(im)
            meta = json.loads((maps_dir / 'hair_lanes.json').read_text(encoding='utf-8'))

            self.assertEqual(da.shape, (128, 128, 4))
            self.assertEqual(meta['size'], 128)
            self.assertEqual(set(meta['lanes'].keys()), set(small_layout.keys()))
            # Transparent gutter + opaque strand cores + non-trivial RGB shading
            self.assertEqual(int(da[0, 0, 3]), 0)
            self.assertGreater(int(da[:32, :28, 3].max()), 150)
            self.assertGreater(float(da[:32, :28, 0].std()), 5.0)
            # HRT root-to-tip R channel rises from top to bottom of base lane
            self.assertLess(float(hrt[2:6, 6:22, 0].mean()), float(hrt[24:30, 6:22, 0].mean()))
            # FLOW B is 128 and G >= 128 (downward along lane)
            self.assertTrue(np.all(flow[..., 2] == 128))
            self.assertGreaterEqual(int(flow[:64, :112, 1].min()), 128)


# ===========================================================================
# 4. hair_chart.py
# ===========================================================================

class TestHairChart(unittest.TestCase):
    def test_textures_lookup_scatter_chart_draw_regions_and_cli(self):
        p = core.person(1)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _make_hair_fixture(root, p, size=32)
            with mock.patch.object(core, 'MAPS', root / 'maps'), \
                    mock.patch.object(core, 'PINNED_STAGE', root / 'pinned'), \
                    mock.patch.object(core, 'WORK', root / 'work'), \
                    mock.patch.object(hair_mesh, 'FOLDER', root / 'hair_mesh'):
                # textures(): pinned vs working vs fallback when working file missing
                pin_maps = hair_chart.textures(p, 'D', pinned=True)
                wrk_maps = hair_chart.textures(p, 'D', pinned=False)
                self.assertEqual(pin_maps[0].shape, (32, 32, 3))
                self.assertNotEqual(int(pin_maps[1][16, 16, 0]), int(wrk_maps[1][16, 16, 0]))
                (root / 'maps' / p.key / f'T_SJ2_{p.key}_Face_D.png').unlink()
                fb_maps = hair_chart.textures(p, 'D', pinned=False)
                np.testing.assert_array_equal(fb_maps[1], pin_maps[1])
                # Restore working face map for remaining checks
                Image.fromarray(wrk_maps[1]).save(root / 'maps' / p.key / f'T_SJ2_{p.key}_Face_D.png')

                # lookup() samples per-slot nearest texel with V flip and clamping
                m0 = np.full((8, 8, 3), (10, 20, 30), dtype='u1')
                m1 = np.full((8, 8, 3), (200, 150, 100), dtype='u1')
                m1[0, 7] = (250, 10, 5)  # u=1, v=1 -> row=0, col=7
                got = hair_chart.lookup([m0, m1], np.array([0, 1]), np.array([[0.5, 0.5], [1.2, 1.2]]))
                np.testing.assert_allclose(got[0], [10.0, 20.0, 30.0])
                np.testing.assert_allclose(got[1], [250.0, 10.0, 5.0])

                # scatter() generates valid barycentric weights, denser for smaller step
                sv = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [0.0, 10.0, 0.0], [120.0, 0.0, 0.0]], dtype='d')
                st = np.array([[0, 1, 2], [0, 3, 2]], dtype='i')
                ids_c, w_c = hair_chart.scatter(sv, st, step=5.0)
                ids_f, w_f = hair_chart.scatter(sv, st, step=2.0)
                self.assertGreater(len(ids_f), len(ids_c))
                np.testing.assert_allclose(w_f.sum(axis=1), 1.0, atol=1e-6)
                self.assertTrue(np.all(w_f >= 0.0) and np.all(w_f <= 1.0))

                # Chart place(), dots() depth-buffering, and save() across flip/under views
                chart = hair_chart.Chart('front', box=(-50, -50, 50, 50), zoom=0.5)
                self.assertEqual(chart.size, (50, 50))
                px, py, pz = chart.place(np.array([[0.0, -10.0, 0.0], [0.0, 10.0, 0.0]], dtype='d'))
                self.assertAlmostEqual(float(px[0]), 25.0)
                self.assertAlmostEqual(float(py[0]), 25.0)
                self.assertGreater(float(pz[0]), float(pz[1]))
                chart.dots(
                    np.array([[0.0, 10.0, 0.0], [0.0, -10.0, 0.0]], dtype='d'),
                    np.array([[10.0, 20.0, 30.0], [220.0, 50.0, 40.0]], dtype='f'),
                )
                np.testing.assert_allclose(chart.image[25, 25], [220.0, 50.0, 40.0])
                for side in ('back', 'under'):
                    sc = hair_chart.Chart(side, box=(-40, -40, 40, 40), zoom=0.5)
                    out_p = root / 'charts' / f'{side}.png'
                    sc.save(out_p, 'test', lines=[(np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 10.0]]), (255, 0, 0))])
                    self.assertTrue(out_p.is_file())

                # draw() with empty/clipped view (box far away hits continue) + real front view
                paths = hair_chart.draw(p.i, ['front'], zoom=0.5, pinned=True, box=(-70, -50, 70, 110))
                self.assertEqual(len(paths), 1)
                self.assertTrue(paths[0].is_file())
                with Image.open(paths[0]) as im:
                    self.assertGreater(float(np.asarray(im, dtype='f').std()), 10.0)
                empty_paths = hair_chart.draw(p.i, ['front'], zoom=0.5, folder=root / 'empty', box=(200, 200, 240, 240))
                self.assertTrue(empty_paths[0].is_file())

                # regions() blends region tint + green roots + red goals
                mesh = hair_mesh.load(p.i)
                n_v = len(mesh['v'])
                own_a = np.zeros(n_v, dtype=bool)
                own_a[:20] = True
                root_m = np.zeros(n_v, dtype=bool)
                root_m[:5] = True
                goal_m = np.zeros(n_v, dtype=bool)
                goal_m[15:20] = True
                fake_groom = mock.Mock()
                fake_groom.body = mock.Mock(v=mesh['v'], tri=mesh['tri'])
                fake_groom.own = {'crown': own_a}
                fake_groom.spec = {'masses': [{'name': 'crown'}]}
                fake_groom.ends.return_value = (root_m, goal_m)
                with mock.patch.object(hair_groom, 'Groom', return_value=fake_groom):
                    paint_fn = hair_chart.regions(p.i)
                    rgb_in = np.full((2, 3), 100.0, dtype='f')
                    tri_ids = np.array([0, len(mesh['tri']) - 1])
                    w = np.array([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]], dtype='f')
                    tinted = paint_fn(np.zeros((2, 3)), rgb_in, tri_ids, w)
                    # Vertex 0 is root -> heavily tinted green (0, 255, 0)
                    self.assertGreater(float(tinted[0, 1]), 220.0)
                    # Last triangle is outside own -> unchanged
                    np.testing.assert_allclose(tinted[1], [100.0, 100.0, 100.0], atol=1e-4)

                    # CLI main() with --working --regions
                    buf = io.StringIO()
                    argv = [
                        'hair_chart.py', '--ids', str(p.i), '--sides', 'front',
                        '--zoom', '0.5', '--box', '-60', '-40', '60', '100', '--working', '--regions',
                    ]
                    with mock.patch.object(sys, 'argv', argv), contextlib.redirect_stdout(buf):
                        hair_chart.main()
                    self.assertIn(f'{p.i:02d}_front.png', buf.getvalue())


# ===========================================================================
# 5. hair_maps.py
# ===========================================================================

class TestHairMaps(unittest.TestCase):
    def test_helpers_vertex_fields_bake_and_cli(self):
        p = core.person(1)

        # dye(): bright (power branch) and ultra-dark (linear branch)
        d_bright = hair_maps.dye({'dye': '906040', 'scalp': 0.32})
        d_dark = hair_maps.dye({'dye': '020202', 'scalp': 0.1})
        self.assertGreater(float(d_bright[0]), float(d_bright[2]))
        self.assertLess(float(d_bright[0]), 144.0)
        self.assertTrue(np.all(d_dark >= 0.0) and np.all(d_dark < 5.0))

        # on_brow(): matches kind='brow' (default) inside bounds, ignores y>=85 and non-brow kinds
        spec_b = {
            'brows': [
                {'line': [[10.0, 30.0, 6.0], [30.0, 32.0, 6.0]]},
                {'kind': 'whisker', 'line': [[10.0, -10.0, 6.0], [30.0, -10.0, 6.0]]},
            ],
        }
        pts_b = np.array([
            [20.0, 20.0, 31.0],   # on brow
            [20.0, 95.0, 31.0],   # behind face -> False
            [20.0, 20.0, -10.0],  # on whisker only -> False
        ], dtype='d')
        self.assertEqual(hair_maps.on_brow(spec_b, pts_b).tolist(), [True, False, False])

        # open_face(): protects nostrils, sub-nasal underside, and lips; 0 on forehead and back of head
        unit = p.height * fc.WINDOW / fc.UNITS * 1000.0
        nx0, ny0 = hair_maps.NOSTRILS[p.i - 1][0][:2]
        lip_l, lip_r, lip_seam = fc.LIPS[p.i][:3]
        lip_x = 0.5 * (lip_l + lip_r)
        lip_y = float(np.mean(lip_seam))
        pts_f = np.array([
            [(nx0 - 128.0) * unit, 10.0, (128.0 - ny0) * unit],     # nostril -> ~1
            [(lip_x - 128.0) * unit, 12.0, (128.0 - lip_y) * unit],  # lip -> ~1
            [0.0, 10.0, (128.0 - 30.0) * unit],                      # forehead -> 0
            [(lip_x - 128.0) * unit, 60.0, (128.0 - lip_y) * unit],  # behind y=48 -> 0
        ], dtype='d')
        prot = hair_maps.open_face(p.i, p.height, pts_f)
        self.assertGreater(float(prot[0]), 0.9)
        self.assertGreater(float(prot[1]), 0.9)
        self.assertAlmostEqual(float(prot[2]), 0.0, places=5)
        self.assertAlmostEqual(float(prot[3]), 0.0, places=5)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _, groom_path, spec = _make_hair_fixture(root, p, size=64)

            with mock.patch.object(core, 'MAPS', root / 'maps'), \
                    mock.patch.object(core, 'PINNED_STAGE', root / 'pinned'), \
                    mock.patch.object(hair_mesh, 'FOLDER', root / 'hair_mesh'), \
                    mock.patch.object(hair_groom, 'FOLDER', root / 'groom'):
                # Early return when settings empty
                with mock.patch.object(core, 'settings', return_value={}):
                    hair_maps.bake(p)

                # Inspect vertex_fields directly
                with np.load(groom_path) as f:
                    data = {k: f[k] for k in f.files}
                body, carried, band, cover, stray, mend, cloth = hair_maps.vertex_fields(p, data, ['side_lock'], spec)
                region = data['region'] > 0
                self.assertTrue(np.all(band[region] == 1.0))
                self.assertGreater(float(stray.max()), 0.5)
                self.assertGreater(float(mend.sum()), 0.0)
                self.assertGreater(float(cloth.sum()), 0.0)
                self.assertTrue(np.all(cover[cloth > 0.5] == 1.0))
                # across() smoothly fills unknown vertices from surrounding skin
                self.assertTrue(np.all(np.isfinite(carried)))
                self.assertGreater(float(carried[region, 0].mean()), float(carried[region, 2].mean()))

                # Auto-solve path: remove groom.npz, verify bake() invokes hair_groom.solve()
                saved_groom_bytes = groom_path.read_bytes()
                groom_path.unlink()
                solve_calls = []

                def fake_solve(i):
                    solve_calls.append(i)
                    groom_path.write_bytes(saved_groom_bytes)

                with mock.patch.object(core, 'settings', return_value=spec), \
                        mock.patch.object(hair_groom, 'solve', side_effect=fake_solve):
                    hair_maps.bake(p)
                self.assertEqual(solve_calls, [p.i])

                # Verify updated working maps (D darkened on scalp, N flat Z>0.5, ORM matte/dark, MSK hair B>0)
                with Image.open(core.map_path(p, 'D', False)) as im:
                    d_out = np.asarray(im, dtype='f')
                with Image.open(core.map_path(p, 'N', False)) as im:
                    n_out = np.asarray(im, dtype='f')
                with Image.open(core.map_path(p, 'ORM', False)) as im:
                    orm_out = np.asarray(im, dtype='f')
                with Image.open(core.map_path(p, 'MSK', False)) as im:
                    msk_out = np.asarray(im, dtype='f')
                # Crown sits near upper-middle UV of body sheet -> darkened D, flattened N (Z>0.5), high roughness & B mask
                self.assertLess(float(d_out[..., 0].min()), 80.0)
                self.assertGreater(float(n_out[..., 2].min()), 191.0)
                self.assertGreater(float(orm_out[..., 1].max()), 200.0)
                self.assertGreater(float(msk_out[..., 2].max()), 150.0)

                # Hit `if not chart.any(): continue` by testing bake with empty region on face slot
                data_body_only = dict(data)
                data_body_only['region'] = np.where(data['region'] == 1, 1, 0).astype('b')
                np.savez(groom_path, **data_body_only)
                spec_no_lump = {'dye': '3a2a20', 'masses': [{'name': 'crown'}], 'lumps': []}
                with mock.patch.object(core, 'settings', return_value=spec_no_lump):
                    hair_maps.bake(p)

                # CLI __main__ path via runpy (fast no-op settings)
                with mock.patch.object(core, 'settings', return_value={}), \
                        mock.patch.object(sys, 'argv', ['hair_maps.py', '--ids', str(p.i)]):
                    runpy.run_path(str(R2_DIR / 'hair_maps.py'), run_name='__main__')


# ===========================================================================
# 6. hero_maps.py
# ===========================================================================

class TestHeroMaps(unittest.TestCase):
    def setUp(self):
        self._orig_contours = getattr(fc.contours, 'usual', fc.contours)

    def tearDown(self):
        fc.contours = self._orig_contours
        for tbl in (fc.LANDMARKS, fc.LIDS, fc.LIPS, fc.TRACES):
            tbl.pop(hm.I, None)

    def test_surface_costume_reach_mend_chart_powder_liner_and_main(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dump, settings = _make_hero_fixture(root, size=64)
            hero_dir = root / 'hero'
            maps_out = hero_dir / 'maps'
            pin_dir = root / 'pinned_hero'
            orig_view_def = hero_maps.Chart.view.__defaults__
            try:
                hero_maps.Chart.view.__defaults__ = (64,)
                with mock.patch.object(hero_maps, 'SIZE', 64), \
                        mock.patch.object(hero_maps.heal, 'SIZE', 64), \
                        mock.patch.object(hc, 'SIZE', 64), \
                        mock.patch.object(hc, 'HERE', hero_dir), \
                        mock.patch.object(hc, 'MAPS', maps_out), \
                        mock.patch.object(hc, 'DUMP', hero_dir / 'source.npz'), \
                        mock.patch.object(hc, 'PART', hero_dir / 'hair_part.npz'), \
                        mock.patch.object(hc, 'PINNED_MAPS', pin_dir), \
                        mock.patch.object(core, 'settings', return_value=settings):
                    # surface() builds and caches skin_texels.npz, then reloads identical arrays
                    s1 = hero_maps.surface(dump)
                    self.assertTrue((hero_dir / 'skin_texels.npz').is_file())
                    s2 = hero_maps.surface(dump)
                    np.testing.assert_array_equal(s1.key, s2.key)
                    np.testing.assert_allclose(s1.p, s2.p)
                    self.assertTrue(s1.shared.any())

                    # reach(): point spot and segment spot, front side < 1, back/far == 1e9
                    g_pt = hero_maps.reach(s1, {'at': [0.0, 1355.0], 'radius': 8.0})
                    self.assertLess(float(g_pt.min()), 0.5)
                    self.assertEqual(float(g_pt.max()), 1e9)
                    g_seg = hero_maps.reach(s1, {'at': [[-15.0, 1375.0], [-5.0, 1375.0]], 'radius': [4.0, 4.0], 'view': 15.0})
                    self.assertLess(float(g_seg.min()), 1.0)

                    # mend() error branches: nothing to mend + insufficient sound ring
                    raw_maps = {
                        tag: np.asarray(Image.open(pin_dir / f'T_HuaYan_Body_{tag}.png'))[s1.row, s1.col, :3].astype('f')
                        for tag in hc.TAGS
                    }
                    all_free = np.ones(len(s1.p), dtype=bool)
                    with self.assertRaisesRegex(ValueError, 'Nothing to mend'):
                        hero_maps.mend(s1, raw_maps, {'at': [500.0, 1900.0], 'radius': 5.0}, all_free, all_free)
                    with self.assertRaisesRegex(ValueError, 'No sound skin'):
                        hero_maps.mend(s1, raw_maps, {'at': [0.0, 1355.0], 'radius': 5.0}, np.zeros(len(s1.p), bool), all_free)

                    # main() end-to-end: heals chest stain, powders eyes, opens eyes, dries liner, locks costume
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf):
                        hero_maps.main()
                    out_txt = buf.getvalue()
                    self.assertIn('texels above the chest changed', out_txt)
                    self.assertTrue((hero_dir / 'locked_texels.npz').is_file())
                    locked_keys = np.load(hero_dir / 'locked_texels.npz')['key']
                    self.assertGreater(len(locked_keys), 0)

                    # Check clear_of_eyes behavioral contract after hm.register()
                    eye0 = fc.LANDMARKS[hm.I][0]
                    cx0, cy0 = 0.5 * (eye0[0] + eye0[2]), 0.5 * (eye0[1] + eye0[3])
                    gaps = hero_maps.clear_of_eyes(
                        np.array([cx0, cx0, 10.0]),
                        np.array([cy0, cy0 - 10.0, 10.0]),
                    )
                    self.assertEqual(float(gaps[0]), 0.0)
                    self.assertGreater(float(gaps[1]), 1.0)
                    self.assertEqual(float(gaps[2]), 99.0)

                    # Verify output maps: stain lifted, normals outward Z>0.5, locked costume unchanged
                    for tag in hc.TAGS:
                        out_p = maps_out / f'T_HuaYan_Body_{tag}.png'
                        self.assertTrue(out_p.is_file())
                    with Image.open(maps_out / 'T_HuaYan_Body_D.png') as im_out, \
                            Image.open(pin_dir / 'T_HuaYan_Body_D.png') as im_pin:
                        arr_out = np.asarray(im_out, dtype='f')
                        arr_pin = np.asarray(im_pin, dtype='f')
                    # Chest dark stain lifted toward surrounding skin
                    stain_r = slice(int(64 * 0.51), int(64 * 0.57))
                    stain_c = slice(int(64 * 0.23), int(64 * 0.27))
                    self.assertGreater(float(arr_out[stain_r, stain_c, 0].mean()), float(arr_pin[stain_r, stain_c, 0].mean()) + 20.0)
                    # Locked costume texels identical to pinned
                    lk_mask = np.isin(s1.key, locked_keys)
                    np.testing.assert_array_equal(
                        arr_out[s1.row[lk_mask], s1.col[lk_mask]],
                        arr_pin[s1.row[lk_mask], s1.col[lk_mask]],
                    )
                    with Image.open(maps_out / 'T_HuaYan_Body_N.png') as im_n:
                        self.assertGreater(float(np.asarray(im_n)[..., 2].min()), 191.0)

                    # Guardrail: touching a locked costume texel raises ValueError
                    def tamper_locked(chart, _amount):
                        chart.store['D'][lk_mask] = np.array([10.0, 20.0, 30.0], dtype='f')

                    with mock.patch.object(hero_maps, 'liner', side_effect=tamper_locked):
                        with self.assertRaisesRegex(ValueError, 'costume texels changed'):
                            hero_maps.main()
            finally:
                hero_maps.Chart.view.__defaults__ = orig_view_def


# ===========================================================================
# 7. hero_roots.py
# ===========================================================================

class TestHeroRoots(unittest.TestCase):
    def test_surface_built_held_and_cards(self):
        verts, tri = _make_closed_ellipsoid(center=(0.0, 0.0, 1.46), radii=(0.09, 0.09, 0.14))
        surf = hero_roots.Surface(verts[tri])

        # Signed distance: close (<4 mm) and far (>4 mm winding number) inside & outside
        probe = np.array([
            [0.0, -0.092, 1.46],  # +2 mm outside
            [0.0, -0.088, 1.46],  # -2 mm inside
            [0.0, -0.115, 1.46],  # +25 mm outside (winding < 0.5)
            [0.0, -0.060, 1.46],  # -30 mm inside (winding > 0.5)
        ], dtype='d')
        dists = surf(probe)
        self.assertTrue(0.5 < float(dists[0]) < 3.5)
        self.assertTrue(-3.5 < float(dists[1]) < -0.5)
        self.assertGreater(float(dists[2]), 20.0)
        self.assertLess(float(dists[3]), -20.0)

        # Surface.built() filters out JEWELRY and CARDS slots
        with tempfile.TemporaryDirectory() as td:
            surf_path = Path(td) / 'surface.npz'
            slots = np.full(len(tri), hc.SKIN, dtype='i')
            slots[:2] = hc.JEWELRY
            slots[2:4] = hc.CARDS
            np.savez(surf_path, v=verts.astype('f'), tri=tri, slot=slots)
            with mock.patch.object(hc, 'SURFACE', surf_path):
                built = hero_roots.Surface.built()
            self.assertEqual(len(built.faces), len(tri) - 4)

        # held() boundary semantics
        ok = hero_roots.held(
            np.array([-6.5, -6.0, 0.0, 0.9, 1.0, 0.0]),
            np.array([1.50, 1.50, 1.50, 1.50, 1.50, 1.42]),
        )
        self.assertEqual(ok.tolist(), [False, True, True, True, False, False])

        # Cards.near() and move()
        c0 = _make_card([[0.0, -0.09, 1.48], [0.0, -0.095, 1.44], [0.0, -0.095, 1.40]])
        c1 = _make_card([[0.012, -0.09, 1.48], [0.012, -0.095, 1.44], [0.012, -0.095, 1.40]])
        c2 = _make_card([[0.20, -0.09, 1.48], [0.20, -0.095, 1.44], [0.20, -0.095, 1.40]])
        cards_obj = hero_roots.Cards([c0['p'], c1['p'], c2['p']])
        least, pt_fn = cards_obj.near(np.array([0.0, -0.09, 1.48]), own=0)
        self.assertTrue(np.isinf(least[0]) and np.isinf(least[2]))
        self.assertAlmostEqual(float(least[1]), 8.0, delta=0.5)
        self.assertAlmostEqual(float(np.linalg.norm(pt_fn(1) - np.array([0.0, -0.09, 1.48])) * 1000.0), float(least[1]), places=3)
        cards_obj.move(1, c1['p'] + np.array([0.002, 0.0, 0.0]))
        least2, _ = cards_obj.near(np.array([0.0, -0.09, 1.48]), own=0)
        self.assertAlmostEqual(float(least2[1]), 10.0, delta=0.5)

    def test_cut_lead_and_mend(self):
        verts, tri = _make_closed_ellipsoid(center=(0.0, 0.0, 1.46), radii=(0.09, 0.09, 0.14))
        surf = hero_roots.Surface(verts[tri])

        # cut() no-op when outside or shallow
        shallow = _make_card([[0.0, -0.092, 1.48], [0.0, -0.095, 1.45]])
        self.assertFalse(hero_roots.cut(shallow, np.array([0.0, 1.0]), np.array([2.0, 5.0])))
        self.assertFalse(hero_roots.cut(shallow, np.array([0.0, 1.0]), np.array([-2.0, 2.0])))

        # lead(): skin behind start adds 2 rows; skin in front falls back to shift()
        outward_card = _make_card([[0.0, -0.094, 1.46], [0.0, -0.099, 1.46], [0.0, -0.105, 1.46], [0.0, -0.112, 1.46]])
        dist_add = hero_roots.lead(outward_card, surf)
        self.assertEqual(len(outward_card['p']), 6)
        self.assertGreater(dist_add, 1.0)
        self.assertLessEqual(float(surf(outward_card['p'][0]).max()), 0.2)

        inward_card = _make_card([[0.0, -0.094, 1.46], [0.0, -0.086, 1.46], [0.0, -0.094, 1.42], [0.0, -0.095, 1.39]])
        dist_shift = hero_roots.lead(inward_card, surf)
        self.assertEqual(len(inward_card['p']), 4)
        self.assertGreater(dist_shift, 0.5)

        # Full mend(): held, deep cut, long split, near-skin lead, card-to-card shift, near-card accept
        c_held = _make_card([[0.0, -0.0895, 1.47], [0.0, -0.095, 1.44], [0.0, -0.096, 1.41], [0.0, -0.096, 1.38]])
        c_deep = _make_card([
            [0.0, -0.075, 1.47], [0.0, -0.085, 1.46], [0.0, -0.094, 1.45],
            [0.0, -0.098, 1.42], [0.0, -0.098, 1.39],
        ])
        c_long = _make_card([[0.0, -0.0895, 1.46], [0.0, -0.096, 1.375], [0.0, -0.096, 1.35]])
        c_ear = _make_card([[0.0, -0.094, 1.46], [0.0, -0.100, 1.46], [0.0, -0.106, 1.45], [0.0, -0.106, 1.42]])
        c_free_far = _make_card([[-0.011, -0.096, 1.41], [-0.011, -0.098, 1.38], [-0.011, -0.098, 1.35]])
        c_free_near = _make_card([[0.005, -0.096, 1.41], [0.005, -0.098, 1.38], [0.005, -0.098, 1.35]])
        cards = [c_held, c_deep, c_long, c_ear, c_free_far, c_free_near]

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            moved = hero_roots.mend(cards, surf)
        self.assertIn('hidden ends cut', buf.getvalue())
        self.assertEqual({m[1] for m in moved}, {'skin', 'card'})
        self.assertGreaterEqual(float(hero_roots.seat([c_deep['p']], surf)[0]), -hero_roots.UNDER)
        long_steps = np.linalg.norm(np.diff(c_long['p'].mean(1), axis=0), axis=1) * 1000.0
        self.assertLessEqual(float(long_steps.max()), hero_roots.STEP)
        self.assertEqual(len(c_ear['p']), 6)
        dist_to_others, _ = hero_roots.Cards([c['p'] for c in cards]).near(c_free_far['p'][0].mean(0), own=4)
        self.assertLess(float(dist_to_others.min()), hero_roots.NEAR)
        for c in cards:
            np.testing.assert_allclose(c['root'], c['p'][0].mean(0))


if __name__ == '__main__':
    unittest.main()
