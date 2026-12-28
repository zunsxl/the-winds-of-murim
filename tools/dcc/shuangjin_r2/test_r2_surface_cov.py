"""Self-contained pure-Python unit tests for tools/dcc/shuangjin_r2/surface_*.py.

Exercises all 7 pure-Python surface pipeline modules using compact synthetic
in-memory / TemporaryDirectory fixtures (zero Git LFS or repo binary reads):
- surface_atlas.py
- surface_look.py
- surface_maps.py
- surface_paint.py
- surface_parts.py
- surface_rim.py
- surface_skin.py
"""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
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
import surface_atlas as satlas  # noqa: E402
import surface_look as slook  # noqa: E402
import surface_maps as smaps  # noqa: E402
import surface_paint as spaint  # noqa: E402
import surface_parts as sparts  # noqa: E402
import surface_rim as srim  # noqa: E402
import surface_skin as sskin  # noqa: E402

_ORIG_YARN = spaint.Yarn
_SHARED: dict = {}


class _FastYarn(_ORIG_YARN):
    """64x64 Yarn subclass so full compose() tests run in milliseconds."""

    def __init__(self, seed, size=64, span=640.0):
        super().__init__(seed, size=min(size, 64), span=span)


def _grid_mesh(xs, ys, pos_fn, uv_box, group_fn, slot_id=0):
    """Build a triangulated grid with outward corner normals and per-corner UVs."""
    nu, nv = len(xs), len(ys)
    uu, vv = np.meshgrid(xs, ys)
    verts = np.asarray(pos_fn(uu, vv), dtype='d').reshape(-1, 3)
    top = np.asarray(group_fn(uu, vv), dtype='i').reshape(-1)
    u0, v0, u1, v1 = uv_box
    gu, gv = np.meshgrid(np.linspace(u0, u1, nu), np.linspace(v0, v1, nv))
    uv_vert = np.stack((gu, gv), axis=-1).reshape(-1, 2).astype('f')

    grid = np.arange(nu * nv, dtype='i').reshape(nv, nu)
    a, b, c, d = grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]
    tri = np.concatenate([
        np.stack((a, b, c), axis=-1).reshape(-1, 3),
        np.stack((a, c, d), axis=-1).reshape(-1, 3),
    ])
    p = verts[tri]
    fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    return verts, tri, uv_vert[tri], np.repeat(fn[:, None, :], 3, axis=1).astype('f'), np.full(len(tri), slot_id, dtype='i'), top


def _cyl_mesh(cx, cy, rx, ry, z0, z1, n_seg, n_z, uv_box, group_fn, slot_id=0, a0=0.0, a1=2.0 * np.pi):
    """Build an outward-facing cylinder or curved shell around (cx, cy)."""
    def pos_fn(ang, zz):
        return np.stack((cx + rx * np.sin(ang), cy - ry * np.cos(ang), zz), axis=-1)

    verts, tri, uv, _, slot, top = _grid_mesh(
        np.linspace(a0, a1, n_seg), np.linspace(z0, z1, n_z), pos_fn, uv_box, group_fn, slot_id=slot_id,
    )
    radial = np.stack(((verts[:, 0] - cx) / max(rx, 1e-6), (verts[:, 1] - cy) / max(ry, 1e-6), np.zeros(len(verts))), 1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-9)
    p = verts[tri]
    flip = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * radial[tri].mean(1)).sum(1) < 0.0
    tri[flip] = tri[flip, ::-1]
    return verts, tri, uv, radial[tri].astype('f'), slot, top


def _arm_mesh(side_sign, groups, uv_box):
    """Horizontal arm + hand cylinder along +X (left) or -X (right)."""
    s, sfx = side_sign, ('_l' if side_sign > 0 else '_r')
    xs = np.linspace(0.18, 0.77, 13) * s
    angs = np.linspace(-np.pi, np.pi, 11)

    def pos_fn(xx, ang):
        ax = np.abs(xx)
        rad_y = np.where(ax > 0.64, 0.036, 0.040)
        rad_z = np.where(ax > 0.64, 0.018, 0.038)
        cz = 1.40 - 0.04 * np.clip((ax - 0.18) / 0.46, 0.0, 1.0)
        return np.stack((xx, rad_y * np.sin(ang), cz + rad_z * np.cos(ang)), axis=-1)

    def grp_fn(xx, ang):
        ax = np.abs(xx)
        out = np.full(ax.shape, groups.index('upperarm' + sfx), dtype='i')
        out = np.where(ax >= 0.42, groups.index('lowerarm' + sfx), out)
        out = np.where(ax >= 0.63, groups.index('hand' + sfx), out)
        out = np.where((ax >= 0.70) & (ang >= 0.0), groups.index('index_01' + sfx), out)
        return np.where((ax >= 0.70) & (ang < 0.0), groups.index('middle_01' + sfx), out)

    verts, tri, uv, _, slot, top = _grid_mesh(xs, angs, pos_fn, uv_box, grp_fn, slot_id=0)
    cz = 1.40 - 0.04 * np.clip((np.abs(verts[:, 0]) - 0.18) / 0.46, 0.0, 1.0)
    radial = np.stack((np.zeros(len(verts)), verts[:, 1], verts[:, 2] - cz), 1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-9)
    p = verts[tri]
    flip = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * radial[tri].mean(1)).sum(1) < 0.0
    tri[flip] = tri[flip, ::-1]
    return verts, tri, uv, radial[tri].astype('f'), slot, top


def _skeleton_bones():
    """Full synthetic humanoid rig joints required by surface_parts and surface_skin."""
    bones = [
        ('spine_02', (0.0, 0.0, 1.00), (0.0, 0.0, 1.42)),
        ('neck_01', (0.0, 0.0, 1.48), (0.0, 0.0, 1.54)),
        ('neck_02', (0.0, 0.0, 1.54), (0.0, 0.0, 1.58)),
        ('head', (0.0, 0.0, 1.58), (0.0, 0.0, 1.78)),
    ]
    for s, sfx in ((1.0, '_l'), (-1.0, '_r')):
        bones.extend([
            ('upperarm' + sfx, (0.18 * s, 0.0, 1.40), (0.42 * s, 0.0, 1.38)),
            ('lowerarm' + sfx, (0.42 * s, 0.0, 1.38), (0.64 * s, 0.0, 1.36)),
            ('hand' + sfx, (0.64 * s, 0.0, 1.36), (0.70 * s, 0.0, 1.36)),
            ('thigh' + sfx, (0.10 * s, 0.0, 0.70), (0.10 * s, 0.0, 0.40)),
            ('calf' + sfx, (0.10 * s, 0.0, 0.40), (0.10 * s, 0.0, 0.08)),
            ('foot' + sfx, (0.10 * s, 0.0, 0.08), (0.10 * s, -0.06, 0.02)),
            ('ball' + sfx, (0.10 * s, -0.06, 0.02), (0.10 * s, -0.10, 0.01)),
            ('thumb_01' + sfx, (0.67 * s, -0.032, 1.355), (0.69 * s, -0.042, 1.352)),
            ('thumb_02' + sfx, (0.69 * s, -0.042, 1.352), (0.71 * s, -0.048, 1.348)),
            ('thumb_03' + sfx, (0.71 * s, -0.048, 1.348), (0.73 * s, -0.050, 1.342)),
        ])
        for fy, fname in ((-0.024, 'index'), (-0.008, 'middle'), (0.008, 'ring'), (0.024, 'pinky')):
            bones.extend([
                (f'{fname}_01{sfx}', (0.70 * s, fy, 1.360), (0.725 * s, fy, 1.358)),
                (f'{fname}_02{sfx}', (0.725 * s, fy, 1.358), (0.750 * s, fy, 1.354)),
                (f'{fname}_03{sfx}', (0.750 * s, fy, 1.354), (0.770 * s, fy, 1.346)),
            ])
    return np.array([b[0] for b in bones]), np.array([b[1] for b in bones], 'f'), np.array([b[2] for b in bones], 'f')


def _stud_patch_mesh(group_idx, uv_box):
    """Small dense 9x9 front belt patch with a 4 mm dome bump for bumps()/set_studs()."""
    xs, zs = np.linspace(-0.022, 0.022, 9), np.linspace(0.90, 0.944, 9)

    def pos_fn(xx, zz):
        dome = 0.004 * np.exp(-(xx**2 + (zz - 0.922)**2) / (0.006**2))
        return np.stack((xx, -0.118 - dome, zz), axis=-1)

    verts, tri, uv, _, slot, top = _grid_mesh(xs, zs, pos_fn, uv_box, lambda xx, _zz: np.full(xx.shape, group_idx, 'i'))
    p = verts[tri]
    flip = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])[:, 1] > 0.0
    tri[flip] = tri[flip, ::-1]
    fn = np.cross(verts[tri][:, 1] - verts[tri][:, 0], verts[tri][:, 2] - verts[tri][:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    return verts, tri, uv, np.repeat(fn[:, None, :], 3, axis=1).astype('f'), slot, top


def _combine_parts(parts_list):
    """Concatenate geometry tuples into a single mesh dictionary."""
    verts, tris, uvs, norms, slots, tops = [], [], [], [], [], []
    offset = 0
    for v, t, u, n, s, g in parts_list:
        verts.append(v)
        tris.append(t + offset)
        uvs.append(u)
        norms.append(n)
        slots.append(s)
        tops.append(g)
        offset += len(v)
    return dict(
        v=np.vstack(verts).astype('f'), tri=np.vstack(tris).astype('i'),
        uv=np.vstack(uvs).astype('f'), normal=np.vstack(norms).astype('f'),
        slot=np.concatenate(slots).astype('i'), top=np.concatenate(tops).astype('i'),
    )


def _build_humanoid_npz(path: Path) -> None:
    """Create a compact synthetic humanoid bind mesh covering every surface feature."""
    bone_names, heads, tails = _skeleton_bones()
    groups = list(bone_names)
    g_idx = groups.index
    pieces = [
        _cyl_mesh(0.0, 0.0, 0.16, 0.11, 0.60, 1.48, 17, 13, (0.03, 0.54, 0.44, 0.96),
                  lambda a, _z: np.full(a.shape, g_idx('spine_02'), 'i'), a0=-np.pi, a1=np.pi),
    ]
    for s, sfx, u0, u1 in ((1.0, '_l', 0.03, 0.22), (-1.0, '_r', 0.24, 0.43)):
        def leg_grp(_a, zz, suf=sfx):
            out = np.full(zz.shape, g_idx('thigh' + suf), 'i')
            return np.where(zz < 0.12, g_idx('foot' + suf), np.where(zz < 0.42, g_idx('calf' + suf), out))

        pieces.append(_cyl_mesh(0.10 * s, 0.0, 0.06, 0.06, 0.01, 0.60, 11, 11, (u0, 0.04, u1, 0.48), leg_grp))
    pieces.extend([
        _grid_mesh(
            np.linspace(-0.14, 0.14, 5), np.linspace(0.44, 0.59, 4),
            lambda xx, zz: np.stack((xx, np.full_like(xx, -0.14), zz), axis=-1),
            (0.46, 0.04, 0.56, 0.20), lambda xx, _zz: np.where(xx >= 0.0, g_idx('thigh_l'), g_idx('thigh_r')),
        ),
        _arm_mesh(1.0, groups, (0.48, 0.54, 0.72, 0.96)),
        _arm_mesh(-1.0, groups, (0.74, 0.54, 0.97, 0.96)),
        _cyl_mesh(0.0, 0.0, 0.072, 0.072, 1.48, 1.68, 15, 7, (0.58, 0.04, 0.77, 0.26),
                  lambda _a, zz: np.where(zz < 1.56, g_idx('neck_01'), g_idx('head')), a0=-np.pi, a1=np.pi),
        _cyl_mesh(0.0, 0.0, 0.078, 0.078, 1.62, 1.72, 9, 5, (0.79, 0.04, 0.97, 0.24),
                  lambda a, _z: np.full(a.shape, g_idx('head'), 'i'), a0=0.45 * np.pi, a1=1.55 * np.pi),
    ])

    def hat_pos(ang, zz):
        t = (zz - 1.68) / 0.13
        rad = 0.088 * (1.0 - 0.65 * t * t)
        return np.stack((rad * np.sin(ang), -rad * np.cos(ang), zz), axis=-1)

    hv, ht, hu, _, hs, hg = _grid_mesh(
        np.linspace(-np.pi, np.pi, 17), np.linspace(1.68, 1.81, 6), hat_pos,
        (0.58, 0.29, 0.97, 0.49), lambda a, _z: np.full(a.shape, g_idx('head'), 'i'),
    )
    h_rad = np.stack((hv[:, 0], hv[:, 1], np.maximum(hv[:, 2] - 1.66, 0.02)), 1)
    h_rad /= np.maximum(np.linalg.norm(h_rad, axis=1, keepdims=True), 1e-9)
    hp = hv[ht]
    ht[(np.cross(hp[:, 1] - hp[:, 0], hp[:, 2] - hp[:, 0]) * h_rad[ht].mean(1)).sum(1) < 0.0] = ht[
        (np.cross(hp[:, 1] - hp[:, 0], hp[:, 2] - hp[:, 0]) * h_rad[ht].mean(1)).sum(1) < 0.0, ::-1]
    iso_t = np.array([[0, 1, 2]], dtype='i')
    pieces.extend([
        (hv, ht, hu, h_rad[ht].astype('f'), hs, hg),
        _stud_patch_mesh(g_idx('spine_02'), (0.46, 0.24, 0.56, 0.42)),
        # Disconnected island (exercises spread 'lost' fallback & top == -1)
        (np.array([[0.0, 0.145, 1.25], [0.025, 0.145, 1.25], [0.012, 0.145, 1.275]], 'd'), iso_t,
         np.array([[[0.465, 0.46], [0.515, 0.46], [0.49, 0.51]]], 'f'), np.full((1, 3, 3), [0.0, 1.0, 0.0], 'f'),
         np.array([0], 'i'), np.array([-1, -1, -1], 'i')),
        # Sub-pixel tiny body triangle (exercises by_triangle empty-triangle fallback)
        (np.array([[0.0, -0.11, 1.20], [0.002, -0.11, 1.20], [0.001, -0.11, 1.202]], 'd'), iso_t,
         np.array([[[0.0005, 0.0005], [0.0010, 0.0005], [0.0007, 0.0010]]], 'f'),
         np.full((1, 3, 3), [0.0, -1.0, 0.0], 'f'), np.array([0], 'i'), np.array([g_idx('spine_02')] * 3, 'i')),
        # Face shell (slot=1) whose upper rim touches hat at y=-0.088, z=1.68..1.72
        _cyl_mesh(0.0, 0.0, 0.088, 0.088, 1.54, 1.72, 13, 11, (0.06, 0.06, 0.94, 0.94),
                  lambda a, _z: np.full(a.shape, g_idx('head'), 'i'), slot_id=1, a0=-0.42 * np.pi, a1=0.42 * np.pi),
    ])
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, bones=bone_names, head=heads, tail=tails, groups=np.array(groups), **_combine_parts(pieces))


def _write_synthetic_textures(pinned_stage: Path, maps_dir: Path, key: str, size: int = 64) -> None:
    """Create compact synthetic pinned textures, ramie tiles, and R2 weave tiles."""
    tex_root = pinned_stage / 'Textures'
    person_dir = tex_root / key
    person_dir.mkdir(parents=True, exist_ok=True)
    maps_dir.mkdir(parents=True, exist_ok=True)

    gx, gy = np.meshgrid(np.linspace(0, 2 * np.pi, 16, endpoint=False), np.linspace(0, 2 * np.pi, 16, endpoint=False))
    ramie_d = np.clip(227.0 + 10.0 * np.sin(gx * 2.0) * np.cos(gy * 2.0), 0, 255).astype('uint8')
    Image.fromarray(np.repeat(ramie_d[..., None], 3, axis=-1)).save(tex_root / 'T_SJ_Ramie_D.png')
    ramie_n = np.stack((np.clip(128 + 18 * np.cos(gx * 2.0), 0, 255),
                        np.clip(128 + 18 * np.sin(gy * 2.0), 0, 255), np.full_like(ramie_d, 252)), -1).astype('uint8')
    Image.fromarray(ramie_n).save(tex_root / 'T_SJ_Ramie_N.png')

    yy, xx = np.meshgrid(np.linspace(1.0, 0.0, size), np.linspace(0.0, 1.0, size), indexing='ij')
    d_body = np.full((size, size, 3), [70, 75, 85], dtype='f')
    d_body[(xx < 0.45) & (yy > 0.72)] = [55, 65, 82]
    d_body[(xx < 0.45) & (yy >= 0.54) & (yy <= 0.72)] = [110, 90, 65]
    d_body[(xx >= 0.45) & (xx < 0.57) & (yy >= 0.23) & (yy <= 0.43)] = [90, 68, 52]
    d_body[(xx < 0.45) & (yy < 0.50)] = [62, 58, 54]
    d_body[(xx < 0.45) & (yy < 0.18)] = [195, 148, 122]
    d_body[(xx >= 0.47) & (yy >= 0.52)] = [58, 68, 84]
    d_body[((xx >= 0.62) & (xx < 0.73) | (xx >= 0.88)) & (yy >= 0.52)] = [196, 150, 124]
    d_body[(xx >= 0.57) & (xx < 0.78) & (yy < 0.27)] = [188, 146, 122]
    d_body[(xx >= 0.78) & (yy < 0.26)] = [26, 24, 22]
    d_body[(xx >= 0.57) & (yy >= 0.28) & (yy < 0.50)] = [42, 46, 56]
    d_body = np.clip(d_body + (8.0 * np.sin(xx * 24.0) * np.cos(yy * 20.0))[..., None], 5, 250).astype('uint8')

    n_body = np.stack((np.clip(128 + 14 * np.sin(xx * 18.0), 0, 255),
                       np.clip(128 + 14 * np.cos(yy * 18.0), 0, 255), np.full((size, size), 248)), -1).astype('uint8')
    orm_body = np.stack((np.clip(200 + 30 * np.sin(xx * 8.0), 80, 255),
                         np.full((size, size), 175), np.zeros((size, size))), -1).astype('uint8')
    msk_body = np.zeros((size, size, 3), dtype='uint8')
    msk_body[((xx >= 0.62) & (xx < 0.73) | (xx >= 0.88)) & (yy >= 0.52), 0] = 250
    msk_body[((xx >= 0.70) & (xx < 0.73) | (xx >= 0.95)) & (yy >= 0.70) & (yy <= 0.82), 0] = 20
    msk_body[(xx < 0.45) & (yy < 0.18), 0] = 250
    msk_body[(xx >= 0.57) & (xx < 0.78) & (yy < 0.27), 0] = 250
    msk_body[(xx >= 0.78) & (yy < 0.26), 2] = 252
    for tag, arr in (('D', d_body), ('N', n_body), ('ORM', orm_body), ('MSK', msk_body)):
        Image.fromarray(arr).save(person_dir / f'T_SJ_{key}_{tag}.png')

    d_face = np.full((size, size, 3), [194, 146, 120], dtype='f')
    d_face[yy > 0.70] = [42, 46, 56]
    d_face = np.clip(d_face + (5.0 * np.sin(xx * 20.0) * np.cos(yy * 20.0))[..., None], 5, 250).astype('uint8')
    msk_face = np.zeros((size, size, 3), dtype='uint8')
    msk_face[yy <= 0.64, 0] = 252
    msk_face[(yy > 0.64) & (yy <= 0.70), 0] = 120
    orm_face = np.stack((np.full((size, size), 215), np.full((size, size), 138), np.zeros((size, size))), -1).astype('uint8')
    for tag, arr in (('D', d_face), ('N', n_body), ('ORM', orm_face), ('MSK', msk_face)):
        Image.fromarray(arr).save(person_dir / f'T_SJ_{key}_Face_{tag}.png')

    tx, ty = np.meshgrid(np.linspace(0, 2 * np.pi, 32, endpoint=False), np.linspace(0, 2 * np.pi, 32, endpoint=False))
    tiles_meta = {}
    for idx, (name, width_m, base_r) in enumerate((
        ('Hemp', 0.160, 0.88), ('Silk', 0.108, 0.64), ('Leather', 0.150, 0.56), ('Quilt', 0.150, 0.82),
    )):
        pat = 0.5 * np.sin(tx * (3 + idx)) + 0.5 * np.cos(ty * (3 + idx))
        td_rgb = np.repeat(np.clip(212 + 24 * pat, 60, 250).astype('uint8')[..., None], 3, axis=-1)
        tn = np.stack((np.clip(128 + 26 * np.cos(tx * (3 + idx)), 20, 235),
                       np.clip(128 + 26 * np.sin(ty * (3 + idx)), 20, 235), np.full((32, 32), 245)), -1).astype('uint8')
        to = np.stack((np.full((32, 32), 230), np.clip(base_r * 255 + 16 * pat, 40, 248), np.zeros((32, 32))), -1).astype('uint8')
        Image.fromarray(td_rgb).save(maps_dir / f'T_SJ2_{name}_D.png')
        Image.fromarray(tn).save(maps_dir / f'T_SJ2_{name}_N.png')
        Image.fromarray(to).save(maps_dir / f'T_SJ2_{name}_ORM.png')
        lin = sparts.linear(td_rgb / 255.0)
        tiles_meta[name] = {
            'width_m': width_m,
            'mean_linear': [round(float(v), 4) for v in lin.reshape(-1, 3).mean(0)],
            'mean_rough': round(float(to[..., 1].mean() / 255.0), 3),
        }
    (maps_dir / 'tiles.json').write_text(json.dumps(tiles_meta, indent=1), encoding='utf-8')


def _default_surface_conf() -> dict:
    """Rich synthetic surface.json covering garments, patterns, studs, patches, skin & reserved."""
    return {
        'lift': 0.7,
        'rubs': ['front 0.0 1.25 0.06 0.8', 'front 0.0 1.10 0.05', 'front 0.99 0.99 0.05 0.5'],
        'skin': {
            'age': 0.7, 'veins': 0.8, 'work': 0.65, 'soil': 0.5,
            'tone': [0.5, 0.2, 0.2],
            'tones': {'arms': [-1.0, 0.0, 0.0], 'hands': [0.0, 0.8, 0.0], 'legs': [0.0, 0.0, 0.5], 'feet': [-1.5, 0.0, 0.0]},
            'stains': [
                {'dye': '27344A', 'power': 0.65, 'up': 0.4, 'on': 'arms'},
                {'dye': '423022', 'power': 0.45, 'up': 0.4, 'on': 'legs'},
            ],
            'plain': [[0.55, 0.0, 1.37, 0.04]],
            'nape': [-2.5, 0.8, 1.2],
        },
        'garments': {
            'coat': {
                'material': 'hemp', 'dye': '2C3A4A', 'layer': 3, 'round': 5,
                'seeds': ['front -0.08 1.28 0.08 1.28', 'back -0.08 1.28 0.08 1.28', 'front 0.30 1.39'],
                'patches': ['front 0.0 1.30 0.06 0.05 15 0.85', 'front 0.0 0.30 0.05 0.05 0 0.9'],
            },
            'plates': {
                'material': 'iron', 'dye': '64605C', 'layer': 6, 'pattern': 'lamellar',
                'areas': ['front -0.10 1.14 0.10 1.14 0.10 1.00 -0.10 1.00'],
            },
            'belt': {
                'material': 'leather', 'dye': '3A281E', 'layer': 8, 'grain': 90, 'raw': 0.6,
                'studs': {'dye': '7C6238', 'radius': 6.0, 'least': 0.8, 'between': [0.88, 0.97]},
                'seeds': ['front -0.02 0.92 0.02 0.92', 'back -0.08 0.92 0.08 0.92'],
            },
            'trim': {
                'material': 'silk', 'dye': '782824', 'layer': 5, 'hem_of': 'coat', 'width': 45,
                'pattern': 'band', 'thread': 'C8B27A', 'seeds': ['front 0.0 0.64'],
            },
            'cuff': {
                'material': 'linen', 'dye': '807462', 'layer': 4, 'turned': True, 'mirror': True,
                'seeds': ['front 0.45 1.375'],
            },
            'skirt': {
                'material': 'quilt', 'dye': '3B4436', 'layer': 4, 'thin': True,
                'seeds': ['front -0.08 0.52 0.08 0.52'],
            },
            'trousers': {
                'material': 'hemp', 'dye': '2B2826', 'layer': 2, 'mirror': True,
                'seeds': ['front 0.10 0.32 0.10 0.46', 'back 0.10 0.32 0.10 0.46'],
            },
            'hat': {
                'material': 'hemp', 'dye': '262A34', 'layer': 7, 'brow': 1.665,
                'seeds': ['front -0.05 1.74 0.05 1.74', 'back -0.05 1.74 0.05 1.74', 'front 0.0 1.70'],
            },
            'ghost': {
                'material': 'bronze', 'dye': '745C36', 'layer': 9,
                'seeds': ['front 0.99 0.99'],
            },
        },
        'reserved': {
            'hair': {'auto': True, 'seeds': ['back 0.0 1.67']},
            'head': {'auto': True, 'areas': ['front -0.04 1.535 0.04 1.535 0.04 1.49 -0.04 1.49']},
            'skin': {'auto': True, 'seeds': ['front 0.58 1.365', 'front -0.58 1.365', 'front 0.09 0.08 0.11 0.08', 'front -0.11 0.08 -0.09 0.08']},
        },
    }


def setUpModule():
    """Build one shared synthetic workspace + single baked pass so the full suite runs in < 2s."""
    td = tempfile.TemporaryDirectory()
    root = Path(td.name)
    work = root / 'work'
    maps = work / 'maps'
    pinned_stage = root / 'pinned'
    cast_dir = root / 'cast'
    meshes_dir = work / 'surface' / 'mesh'
    grain_dir = work / 'surface' / 'grain'

    p = core.person(1)
    _build_humanoid_npz(meshes_dir / '01.npz')
    _write_synthetic_textures(pinned_stage, maps, p.key, size=64)
    (cast_dir / '01').mkdir(parents=True, exist_ok=True)
    (cast_dir / '01' / 'surface.json').write_text(json.dumps(_default_surface_conf()), encoding='utf-8')
    (cast_dir / '02').mkdir(parents=True, exist_ok=True)
    (cast_dir / '02' / 'surface.json').write_text(json.dumps({'lift': 0.5}), encoding='utf-8')

    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch.object(core, 'WORK', work))
    stack.enter_context(mock.patch.object(core, 'MAPS', maps))
    stack.enter_context(mock.patch.object(core, 'PINNED_STAGE', pinned_stage))
    stack.enter_context(mock.patch.object(core, 'CAST', cast_dir))
    stack.enter_context(mock.patch.object(satlas, 'MESHES', meshes_dir))
    stack.enter_context(mock.patch.object(smaps, 'GRAIN', grain_dir))
    stack.enter_context(mock.patch.object(smaps, 'SIZE', 48))
    stack.enter_context(mock.patch.object(smaps, 'LABELS', 48))
    stack.enter_context(mock.patch.object(smaps, 'MASKS', 32))
    stack.enter_context(mock.patch.object(smaps.compose, '__defaults__', (48, False)))
    stack.enter_context(mock.patch.object(sparts, 'RAY', 110))
    stack.enter_context(mock.patch.object(srim, 'COARSE', 48))
    stack.enter_context(mock.patch.object(spaint, 'Yarn', _FastYarn))
    core.seed_maps(p)

    # One shared compose + write pass captured cleanly for read-only verification
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        made = smaps.compose(p, size=64, loud=True)
    baked_dir = root / 'baked' / p.key
    with contextlib.redirect_stdout(io.StringIO()):
        smaps.write(made, baked_dir)

    _SHARED.update(
        td=td, stack=stack, root=root, work=work, maps=maps, pinned=pinned_stage,
        cast=cast_dir, meshes=meshes_dir, p=p, mesh=satlas.Mesh(1),
        made=made, compose_log=buf.getvalue(), baked_dir=baked_dir,
        yarn=_ORIG_YARN('shared_paint', size=64, span=640.0),
    )


def tearDownModule():
    if 'stack' in _SHARED:
        _SHARED['stack'].close()
    if 'td' in _SHARED:
        _SHARED['td'].cleanup()
    _SHARED.clear()


# =============================================================================
# 1. surface_atlas.py
# =============================================================================

class TestSurfaceAtlas(unittest.TestCase):
    def test_mesh_load_and_missing_subprocess_generation(self):
        missing_npz = _SHARED['meshes'] / '05.npz'
        self.assertFalse(missing_npz.exists())

        def _fake_run(cmd, **_kw):
            self.assertIn('surface_mesh.py', cmd)
            self.assertEqual(cmd[-1], '5')
            shutil.copyfile(_SHARED['meshes'] / '01.npz', missing_npz)

        with mock.patch.object(satlas.subprocess, 'run', side_effect=_fake_run) as m_run:
            mesh = satlas.Mesh(5)
        m_run.assert_called_once()
        self.assertEqual(mesh.p.key, core.person(5).key)
        self.assertGreater(int(mesh.body.sum()), 100)
        self.assertGreater(int((mesh.slot == 1).sum()), 20)
        self.assertIn('head', mesh.joint)
        self.assertIn('', set(mesh.limb.tolist()))
        self.assertIn('spine_02', set(mesh.limb.tolist()))

    def test_atlas_raster_blend_take_image_and_seam_links(self):
        mesh = _SHARED['mesh']
        body = satlas.Atlas(mesh, 64, slot=0)
        face = satlas.Atlas(mesh, 48, slot=1)
        self.assertGreater(len(body.texel), 1000)
        self.assertGreater(len(face.texel), 800)
        np.testing.assert_allclose(np.linalg.norm(body.N, axis=1), 1.0, atol=1e-4)
        self.assertTrue(np.all(body.mm > 0.0))
        vals = np.linspace(0.1, 0.9, len(body.texel), dtype='f')
        img = body.image(vals, fill=-2.0)
        self.assertEqual(img.shape, (64, 64))
        np.testing.assert_allclose(body.take(img), vals, atol=1e-6)
        self.assertEqual(float(img[body.at.reshape(64, 64) < 0][0]), -2.0)
        links = body.links(reach=5.0)
        self.assertGreater(len(links), len(body.texel))
        uv_dist = np.abs(body.row[links[:, 0]] - body.row[links[:, 1]]) + np.abs(body.col[links[:, 0]] - body.col[links[:, 1]])
        self.assertTrue(np.any(uv_dist == 1))
        self.assertTrue(np.any(uv_dist > 6))

    def test_project_depth_order_windows_picture_and_strip(self):
        mesh = _SHARED['mesh']
        for view, y_sign in (('front', -1.0), ('back', 1.0)):
            owner, bary, _lo, _hi = satlas.project(mesh, view, 80, window=(-0.15, 1.0, 0.15, 1.4))
            hit = owner >= 0
            self.assertGreater(int(hit.sum()), 50)
            pts = np.einsum('ij,ijk->ik', bary[hit], mesh.v[mesh.tri[owner[hit]]])
            self.assertGreater(float(np.median(pts[:, 1] * y_sign)), 0.05)

        body_im = np.full((32, 32, 3), [40, 120, 200], dtype='uint8')
        face_im = np.full((32, 32, 3), [220, 160, 130], dtype='uint8')
        pic_both = satlas.picture(mesh, [body_im, face_im], 'front', scale=80, grid=0.2)
        pic_no_grid = satlas.picture(mesh, [body_im, None], 'left', scale=80, grid=0)
        arr = np.asarray(pic_both)
        self.assertTrue(np.any((arr[..., 0] > 200) & (arr[..., 1] > 140)))
        self.assertTrue(np.allclose(arr[0, -1], [118, 124, 126], atol=30))

        dest = _SHARED['root'] / 'atlas_strip' / 'views.jpg'
        satlas.strip(mesh, [body_im, face_im], dest, views=('front', 'back', 'left', 'right'), scale=50)
        self.assertTrue(dest.is_file())
        with Image.open(dest) as im:
            self.assertGreater(im.width, pic_no_grid.width)

    def test_cli_main_strip_and_first_zoom(self):
        buf = io.StringIO()
        with mock.patch.object(sys, 'argv', ['surface_atlas.py', '--ids', '1', '--scale', '45']), \
                contextlib.redirect_stdout(buf):
            satlas.main()
        self.assertTrue((_SHARED['work'] / 'surface' / 'flat' / '01_D.jpg').is_file())
        self.assertIn('01_D.jpg', buf.getvalue())

        argv2 = ['surface_atlas.py', '--ids', '1', '--first', '--scale', '50', '--zoom', 'front:-0.18:1.0:0.18:1.75']
        with mock.patch.object(sys, 'argv', argv2), contextlib.redirect_stdout(io.StringIO()):
            satlas.main()
        self.assertTrue((_SHARED['work'] / 'surface' / 'flat' / '01_D_0.jpg').is_file())


# =============================================================================
# 2. surface_paint.py
# =============================================================================

class TestSurfacePaint(unittest.TestCase):
    @staticmethod
    def _make_place(n_side=24):
        uu, vv = np.meshgrid(np.linspace(0.0, 92.0, n_side), np.linspace(0.0, 92.0, n_side))
        u, v = uu.ravel().astype('f'), vv.ravel().astype('f')
        n = len(u)
        P = np.stack((u * 0.002 - 0.09, np.full(n, -0.1, 'f'), np.linspace(0.02, 1.45, n, dtype='f')), 1)
        N = np.tile(np.array([0.0, -0.6, 0.8], 'f'), (n, 1))
        broad = np.tile(np.array([0.0, -0.7, 0.7], 'f'), (n, 1))
        ao = np.linspace(0.15, 0.95, n, dtype='f')
        ridge = np.linspace(-0.9, 0.9, n, dtype='f')
        over = np.linspace(0.5, 45.0, n, dtype='f')
        under = np.linspace(0.5, 45.0, n, dtype='f')[::-1].copy()
        drop = np.linspace(0.0, 0.4, n, dtype='f')
        fine = np.sin(u * 0.3).astype('f') * 0.25
        rub = np.where(u > 60.0, 0.8, 0.0).astype('f')
        return spaint.Place(P, N, broad, u, v, ao, ridge, over, under, drop, fine, rub)

    def test_yarn_fields_periodicity_woven_and_determinism(self):
        y1 = _SHARED['yarn']
        y2 = _ORIG_YARN('shared_paint', size=64, span=640.0)
        for name in ('slub', 'knot', 'cloud', 'drift', 'grit', 'speck'):
            arr = getattr(y1, name)
            self.assertAlmostEqual(float(arr.mean()), 0.0, delta=1e-4)
            self.assertAlmostEqual(float(arr.std()), 1.0, delta=1e-4)
            np.testing.assert_allclose(arr, getattr(y2, name), atol=1e-6)
        self.assertGreaterEqual(float(y1.scratch.min()), 0.0)
        self.assertLessEqual(float(y1.scratch.max()), 1.0)
        u = np.array([12.5, 140.0, 310.2], dtype='f')
        v = np.array([45.0, 220.5, 500.0], dtype='f')
        np.testing.assert_allclose(y1.at('cloud', u, v), y1.at('cloud', u + 640.0, v + 640.0), atol=1e-5)
        w1, w2 = y1.woven(u, v, wide=108.0), y1.woven(u, v, wide=108.0)
        np.testing.assert_allclose(w1, w2, atol=1e-6)
        self.assertTrue(np.all((w1 >= 0.0) & (w1 <= 1.0)))
        self.assertNotEqual(spaint.bolt(1), spaint.bolt(2))

    def test_cloth_materials_roughness_hierarchy_silk_figure_and_wear(self):
        yarn, place = _SHARED['yarn'], self._make_place()
        dye = spaint.hexed('304058')
        self.assertLess(float(spaint.hexed('050403').max()), 0.002)

        res = {k: spaint.cloth(k, dye, place, yarn, {'hem': 7.0}) for k in spaint.CLOTH}
        self.assertGreater(float(res['hemp'].rough.mean()), float(res['quilt'].rough.mean()))
        self.assertGreater(float(res['quilt'].rough.mean()), float(res['linen'].rough.mean()))
        self.assertGreater(float(res['linen'].rough.mean()), float(res['silk'].rough.mean()))
        for out in res.values():
            self.assertTrue(np.all(out.metal == 0.0))
            self.assertGreater(float(out.colour.mean()), 0.01)
            self.assertGreater(float(out.colour.std()), 0.005)
        no_hem = spaint.cloth('hemp', dye, place, yarn, {'hem': 0.0})
        self.assertGreater(float(np.abs(res['hemp'].height - no_hem.height).max()), 0.05)
        brocade = spaint.cloth('silk', dye, place, yarn, {'figure': 108.0})
        self.assertGreater(float(np.abs(brocade.rough - res['silk'].rough).max()), 0.03)
        np.testing.assert_allclose(res['hemp'].colour, spaint.cloth('hemp', dye, place, yarn, {'hem': 7.0}).colour, atol=1e-6)

    def test_leather_raw_vs_dressed_lacquer_and_timber(self):
        yarn, place = _SHARED['yarn'], self._make_place()
        dye = spaint.hexed('4A3022')
        dressed = spaint.leather('leather', dye, place, yarn, {'hem': 6.0, 'raw': 0.0})
        raw_hide = spaint.leather('leather', dye, place, yarn, {'hem': 0.0, 'raw': 0.85})
        self.assertGreater(float(raw_hide.rough.mean()), float(dressed.rough.mean()) + 0.05)
        self.assertGreater(float(np.abs(raw_hide.height - dressed.height).max()), 0.2)

        lac = spaint.lacquer('lacquer', spaint.hexed('3A1816'), place, yarn, {'wear': 0.7})
        tmb = spaint.timber('timber', spaint.hexed('5C4028'), place, yarn, {})
        self.assertTrue(np.all(lac.metal == 0.0) and np.all(tmb.metal == 0.0))
        self.assertLess(float(lac.rough[place.rub > 0.5].mean()), float(lac.rough[place.rub == 0.0].mean()))
        self.assertGreater(float(tmb.colour.std()), 0.002)

    def test_metal_iron_vs_bronze_and_lamellar_armor(self):
        yarn, place = _SHARED['yarn'], self._make_place(n_side=28)
        iron = spaint.metal('iron', spaint.hexed('666460'), place, yarn, {})
        bronze = spaint.metal('bronze', spaint.hexed('7A5E32'), place, yarn, {})
        self.assertGreater(float(iron.metal.mean()), 0.65)
        self.assertGreater(float(bronze.metal.mean()), 0.65)
        self.assertGreater(float(bronze.colour[:, 0].mean() / bronze.colour[:, 2].mean()),
                           float(iron.colour[:, 0].mean() / iron.colour[:, 2].mean()) * 1.3)
        hi_crest = (place.ridge > 0.5) & (place.ao > 0.7)
        hollow = (place.ridge < -0.5) & (place.ao < 0.35)
        self.assertLess(float(iron.rough[hi_crest].mean()), float(iron.rough[hollow].mean()))

        lam = spaint.lamellar('iron', spaint.hexed('605E5A'), place, yarn, {'lace': '4A1E1B'})
        covered = lam.notes['covered']
        self.assertTrue(np.any(covered > 0.6) and np.any(covered < 0.1))
        self.assertLess(float(lam.metal[covered > 0.6].mean()), float(lam.metal[covered < 0.1].mean()) - 0.3)
        self.assertGreater(float(lam.rough[covered > 0.6].mean()), float(lam.rough[covered < 0.1].mean()) + 0.1)

    def test_band_stud_patch_and_helpers(self):
        yarn, place = _SHARED['yarn'], self._make_place(n_side=24)
        base_dye = spaint.hexed('28303E')
        woven = spaint.band('silk', base_dye, place, yarn, {'thread': 'D4B878', 'leaf': 15.0})
        plain = spaint.cloth('silk', base_dye, place, yarn, {})
        self.assertGreater(float(woven.colour.mean()), float(plain.colour.mean()))
        self.assertGreater(float((woven.height - plain.height).max()), 0.1)

        center_idx = len(place.P) // 2
        before_metal, before_ao, before_h = float(plain.metal[center_idx]), plain.ao.copy(), plain.height.copy()
        spaint.stud(plain, place, yarn, spaint.hexed('8A6C3C'), place.P[center_idx], radius=16.0, seed=1)
        self.assertGreater(float(plain.metal[center_idx]), before_metal + 0.3)
        self.assertAlmostEqual(float(plain.height[center_idx]), 0.9, delta=0.05)
        dists = np.linalg.norm(place.P - place.P[center_idx], axis=1) * 1000.0
        foot_ring = (dists > 14.0) & (dists < 20.0)
        self.assertLess(float(plain.ao[foot_ring].min()), float(before_ao[foot_ring].min()) * 0.8)
        self.assertLess(float((plain.height[foot_ring] - before_h[foot_ring]).min()), -0.1)
        self.assertIn('covered', plain.notes)

        mend = spaint.cloth('hemp', base_dye, place, yarn, {})
        before_col = mend.colour.copy()
        on = spaint.patch(mend, place, yarn, spaint.hexed('886644'), (45.0, 45.0, 30.0, 24.0, 20.0), seed=2)
        self.assertTrue(np.any(on > 0.8) and np.any(on < 0.1))
        self.assertGreater(float(np.abs(mend.colour[on > 0.8] - before_col[on > 0.8]).mean()), 0.05)


# =============================================================================
# 3. surface_parts.py
# =============================================================================

class TestSurfaceParts(unittest.TestCase):
    def test_color_spaces_settings_strokes_and_inside(self):
        vals = np.array([0.0, 0.02, 0.18, 0.5, 1.0], dtype='f')
        np.testing.assert_allclose(sparts.srgb(sparts.linear(vals)), vals, atol=1e-5)
        self.assertAlmostEqual(float(sparts.hexed('FFFFFF').mean()), 1.0, places=5)
        self.assertAlmostEqual(float(sparts.lab(np.array([[0.0, 0.0, 0.0]], 'f'))[0, 0]), 0.0, delta=0.1)
        self.assertAlmostEqual(float(sparts.lab(np.array([[1.0, 1.0, 1.0]], 'f'))[0, 0]), 100.0, delta=0.2)

        self.assertIn('garments', sparts.settings(1))
        with self.assertRaises(FileNotFoundError):
            sparts.settings(2)

        st_f = list(sparts.strokes('front 0.1 1.2 0.2 1.3', mirror=True))
        np.testing.assert_allclose(st_f[1][1][:, 0], [-0.1, -0.2])
        st_l = list(sparts.strokes('left 0.1 1.2', mirror=True))
        self.assertEqual((st_l[0][0], st_l[1][0]), ('left', 'right'))
        np.testing.assert_allclose(st_l[1][1], st_l[0][1])

        poly = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
        res = sparts.inside(np.array([[0.5, 0.5], [1.5, 0.5], [0.5, 0.0]]), poly)
        self.assertTrue(bool(res[0]) and not bool(res[1]))

    def test_rays_segment_spread_and_by_triangle(self):
        mesh = _SHARED['mesh']
        atlas = satlas.Atlas(mesh, 48)
        rays = sparts.Rays(mesh)
        t1, _ = rays.line('front', np.array([[0.0, 1.25]]))
        self.assertGreater(len(t1), 0)
        self.assertTrue(rays.covers('front', np.array([[0.0, 1.62]])))
        self.assertEqual(rays.slot, 0)

        conf = _default_surface_conf()
        # Include an exact surface 'at ...' seed, a missed 'at ...' seed, and a face-covered stroke
        p0 = atlas.P[0]
        conf['garments']['coat']['seeds'] = [
            *conf['garments']['coat']['seeds'],
            f'at {p0[0]:.5f} {p0[1]:.5f} {p0[2]:.5f}',
            'at 0.0 0.0 9.0',
        ]
        conf['garments']['hat']['seeds'] = [*conf['garments']['hat']['seeds'], 'front 0.0 1.62']
        colour = atlas.take(sparts.smoothed_paint(mesh.p, 48))
        mask = atlas.take(sparts.pinned(mesh.p, 'MSK', 48))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            names, label, traced, drawn = sparts.segment(atlas, colour, mask, conf)
        self.assertIn('MISSED', buf.getvalue())
        self.assertTrue(np.all(label >= 0))
        self.assertTrue(np.any(traced == names.index(sparts.HEAD)))
        self.assertTrue(np.any(drawn))
        tri_lab = sparts.by_triangle(atlas, label, len(names))
        self.assertEqual(len(tri_lab), len(mesh.tri))
        self.assertTrue(np.all((tri_lab >= 0) & (tri_lab < len(names))))

    def test_grain_limb_axis_dome_turned_and_corners_welded(self):
        made = _SHARED['made']
        detail = made['detail']
        mesh = made['mesh']
        self.assertEqual(detail.shape, (len(mesh.tri), 3, 2))
        self.assertTrue(np.all(np.isfinite(detail)))
        self.assertGreater(float(np.abs(detail[mesh.body]).max()), 0.1)
        self.assertEqual(float(np.abs(detail[~mesh.body]).max()), 0.0)

    def test_round_off_hem_line_border_and_square_off(self):
        atlas = _SHARED['made']['coarse']
        names = ['sleeve', 'cuff', sparts.HEAD, sparts.HAIR, sparts.SKIN]
        uniform = np.zeros(len(atlas.texel), dtype='i')
        self.assertIs(sparts.round_off(atlas, uniform, names), uniform)

        h_low = sparts.hem_line(atlas.P, atlas.P[:, 2] < 0.45, bins=48)
        self.assertAlmostEqual(float(h_low.min()), 0.0, delta=0.02)
        self.assertGreater(float(h_low.max()), 0.30)

        # Dedicated dense left-arm mesh (>60 border links) verifying square_off flattens a jagged cuff
        bone_names, heads, tails = _skeleton_bones()
        groups = list(bone_names)
        av, at, au, _, aslot, atop = _grid_mesh(
            np.linspace(0.42, 0.64, 15), np.linspace(-np.pi, np.pi, 33),
            lambda xx, ang: np.stack((xx, 0.04 * np.sin(ang), 1.38 + 0.04 * np.cos(ang)), axis=-1),
            (0.02, 0.02, 0.98, 0.98), lambda x, _a: np.full(x.shape, groups.index('lowerarm_l'), 'i'),
        )
        rad = np.stack((np.zeros(len(av)), av[:, 1], av[:, 2] - 1.38), 1)
        rad /= np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-9)
        ap = av[at]
        at[(np.cross(ap[:, 1] - ap[:, 0], ap[:, 2] - ap[:, 0]) * rad[at].mean(1)).sum(1) < 0.0] = at[
            (np.cross(ap[:, 1] - ap[:, 0], ap[:, 2] - ap[:, 0]) * rad[at].mean(1)).sum(1) < 0.0, ::-1]
        np.savez(_SHARED['meshes'] / '03.npz', v=av.astype('f'), tri=at.astype('i'), uv=au.astype('f'),
                 normal=rad[at].astype('f'), slot=aslot, top=atop,
                 bones=bone_names, head=heads, tail=tails, groups=np.array(groups))
        arm_atlas = satlas.Atlas(satlas.Mesh(3), 64)
        theta = np.arctan2(arm_atlas.P[:, 1], arm_atlas.P[:, 2] - 1.38)
        jagged = (arm_atlas.P[:, 0] > 0.53 + 0.014 * np.sin(3.0 * theta)).astype('i')
        drawn = np.zeros(len(jagged), dtype=bool)
        drawn[0] = True
        squared = sparts.square_off(arm_atlas, jagged, names, 'cuff', drawn)
        links = arm_atlas.links()
        cut_before = jagged[links[:, 0]] != jagged[links[:, 1]]
        cut_after = squared[links[:, 0]] != squared[links[:, 1]]
        self.assertLess(float(arm_atlas.P[links[cut_after, 0], 0].std()),
                        float(arm_atlas.P[links[cut_before, 0], 0].std()) * 0.65)
        self.assertEqual(int(squared[0]), int(jagged[0]))

    def test_parts_pipeline_and_cli_main(self):
        buf = io.StringIO()
        fast_strip = lambda m, im, dest, **kw: satlas.strip(m, im, dest, scale=45, **kw)
        with mock.patch.object(sys, 'argv', ['surface_parts.py', '--ids', '1', '--size', '48']), \
                mock.patch.object(sparts, 'strip', side_effect=fast_strip), \
                contextlib.redirect_stdout(buf):
            sparts.main()
        self.assertTrue((_SHARED['work'] / 'surface' / 'parts' / '01.jpg').is_file())
        self.assertIn('coat=', buf.getvalue())

        argv2 = ['surface_parts.py', '--ids', '1', '--size', '48', '--zoom', 'front:-0.15:1.1:0.15:1.5']
        fast_pic = lambda m, im, v, _s, g, window=None: satlas.picture(m, im, v, 70, g, window=window)
        with mock.patch.object(sys, 'argv', argv2), mock.patch.object(sparts, 'picture', side_effect=fast_pic), \
                contextlib.redirect_stdout(io.StringIO()):
            sparts.main()
        self.assertTrue((_SHARED['work'] / 'surface' / 'parts' / '01_0.jpg').is_file())


# =============================================================================
# 4. surface_skin.py
# =============================================================================

class TestSurfaceSkin(unittest.TestCase):
    def test_face_tone_low_unit_segment_shins_and_grow(self):
        p, mesh = _SHARED['p'], _SHARED['mesh']
        tone = sskin.face_tone(p)
        self.assertEqual(tone.shape, (3,))
        self.assertGreater(float(tone[0]), 30.0)
        self.assertGreater(float(tone[1]), 2.0)

        np.testing.assert_allclose(np.linalg.norm(sskin.unit(np.array([[3.0, 4.0, 0.0]]))), 1.0)
        np.testing.assert_allclose(sskin.unit(np.array([[0.0, 0.0, 0.0]])), [[0.0, 0.0, 0.0]])

        dist, t = sskin.segment(
            np.array([[0.05, 0.01, 0.0], [-0.02, 0.0, 0.0], [0.15, 0.0, 0.0]]),
            np.array([0.0, 0.0, 0.0]), np.array([0.1, 0.0, 0.0]),
        )
        np.testing.assert_allclose(dist, [10.0, 20.0, 50.0], atol=1e-4)
        np.testing.assert_allclose(t, [0.5, 0.0, 1.0], atol=1e-6)

        P = np.stack((np.linspace(0.0, 0.04, 40), np.zeros(40), np.zeros(40)), 1)
        const = np.ones((40, 3)) * 5.0
        np.testing.assert_allclose(sskin.low(P, const, 0.01), const, atol=1e-4)
        noisy = np.sin(np.arange(40) * 1.9)[:, None] * np.ones((1, 3))
        self.assertLess(float(sskin.low(P, noisy, 0.01).std()), float(noisy.std()) * 0.5)

        foot_pts = np.array([[0.10, 0.0, 0.08], [0.10, 0.0, 0.40], [0.10, 0.0, 0.02]])
        np.testing.assert_allclose(sskin.shins(mesh, foot_pts), [0.0, 1.0, -0.1875], atol=1e-3)

        arr = np.zeros((16, 16, 3), dtype='f')
        self.assertIs(sskin.grow(arr, 16), arr)
        self.assertEqual(sskin.grow(arr, 32).shape, (32, 32, 3))

    def test_hand_frame_veins_and_nape_tanning(self):
        p, mesh, atlas = _SHARED['p'], _SHARED['mesh'], _SHARED['made']['coarse']
        hl = sskin.Hand(mesh, '_l', atlas.P.astype('d'), atlas.N.astype('d'))
        hr = sskin.Hand(mesh, '_r', atlas.P.astype('d'), atlas.N.astype('d'))
        self.assertGreater(float(hl.up[2]), 0.8)
        self.assertGreater(float(hr.up[2]), 0.8)
        self.assertTrue(np.any(hl.near) and np.any(hr.near))
        self.assertLess(float(hl.veins()[hl.near].min()), 10.0)

        head_mask = np.isin(mesh.limb[mesh.tri[atlas.tri, 0]], ('neck_01', 'head'))
        pale_neck = np.full((len(atlas.texel), 3), [0.65, 0.65, 0.65], dtype='f')
        idx, tanned = sskin.nape(p, mesh, atlas, head_mask, pale_neck, [-6.0, 1.0, 1.5])
        idx0, neutral = sskin.nape(p, mesh, atlas, head_mask, pale_neck, [0.0, 0.0, 0.0])
        self.assertGreater(len(idx), 5)
        np.testing.assert_array_equal(idx, idx0)
        self.assertGreater(float(np.median(atlas.P[idx, 1])), 0.0)
        self.assertLess(float(tanned.mean()), float(pale_neck[idx].mean()))
        self.assertLess(float(tanned.mean()), float(neutral.mean()))
        self.assertGreater(float(tanned[:, 0].mean()), float(tanned[:, 2].mean()))

    def test_limbs_skin_invariants_stains_nails_age_and_cuff(self):
        p, mesh, atlas = _SHARED['p'], _SHARED['mesh'], _SHARED['made']['atlas']
        limb_names = mesh.limb[mesh.tri[atlas.tri, 0]]
        skin_mask = np.isin(limb_names, (
            'lowerarm_l', 'hand_l', 'index_01_l', 'middle_01_l',
            'lowerarm_r', 'hand_r', 'index_01_r', 'middle_01_r',
            'calf_l', 'foot_l', 'calf_r', 'foot_r',
        ))
        k = np.flatnonzero(skin_mask)
        ao = np.full(len(k), 0.85, dtype='f')
        uv = (atlas.col[k].astype('f') * 5.0, atlas.row[k].astype('f') * 5.0)
        yarn = _SHARED['yarn']
        cuff_far, cuff_near = np.full(len(k), 99.0, 'f'), np.full(len(k), 2.0, 'f')
        rules_clean = {'age': 0.2, 'veins': 0.2, 'work': 0.2, 'soil': 0.1}
        rules_stained = _default_surface_conf()['skin']

        clean = sskin.limbs(p, mesh, atlas, k, ao, uv, yarn, rules_clean, cuff_far)
        worked = sskin.limbs(p, mesh, atlas, k, ao, uv, yarn, rules_stained, cuff_far)
        shaded = sskin.limbs(p, mesh, atlas, k, ao, uv, yarn, rules_clean, cuff_near)

        self.assertTrue(np.all(np.isfinite(worked.colour)) and np.all(worked.metal == 0.0))
        self.assertGreater(float(worked.colour.mean()), 0.02)
        self.assertLess(float(shaded.colour.mean()), float(clean.colour.mean()) * 0.7)
        self.assertLess(float(shaded.ao.mean()), float(clean.ao.mean()) - 0.2)
        self.assertGreater(float(np.abs(worked.colour - clean.colour).mean()), 0.01)
        self.assertGreater(float(worked.height.std()), float(clean.height.std()))
        self.assertLess(float(worked.notes['skin'].min()), 0.8)
        self.assertAlmostEqual(float(worked.notes['skin'].max()), 1.0, places=3)


# =============================================================================
# 5. surface_rim.py
# =============================================================================

class TestSurfaceRim(unittest.TestCase):
    def test_slope_of_and_sample_bilinear_periodicity(self):
        fake_mesh = type('M', (), {
            'v': np.array([[0.0, 0.0, 0.0], [0.5, 0.0, 0.0], [0.0, 0.0, 0.25]], dtype='d'),
            'tri': np.array([[0, 1, 2]], dtype='i'),
        })()
        uv = np.array([[[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]], dtype='d')
        jac = srim.slope_of(fake_mesh, np.array([0]), uv, size=10.0)
        np.testing.assert_allclose(jac[0, 0], [20.0, 0.0], atol=1e-6)
        np.testing.assert_allclose(jac[0, 2], [0.0, 40.0], atol=1e-6)

        tile_path = _SHARED['root'] / 'grad.png'
        grad = np.zeros((4, 4, 3), dtype='uint8')
        grad[:, :, 0] = np.arange(4)[None, :] * 60
        Image.fromarray(grad).save(tile_path)
        got = srim.sample(tile_path, np.array([0.125, 0.375, 1.125]), np.array([0.5, 0.5, 1.5]))
        np.testing.assert_allclose(got[0], got[2], atol=1e-6)
        self.assertGreater(float(got[1, 0]), float(got[0, 0]))

    def test_strip_early_returns_and_brow_segmentation(self):
        made = _SHARED['made']
        mesh, coarse, names, conf = made['mesh'], made['coarse'], made['names'], made['conf']
        head_idx = names.index(sparts.HEAD)

        _, out_none = srim.strip(mesh, coarse, np.full(len(coarse.texel), head_idx, 'i'), names, conf)
        self.assertTrue(np.all(out_none == head_idx))

        only_low = np.where(coarse.P[:, 2] < 0.4, names.index('trousers'), head_idx).astype('i')
        _, out_far = srim.strip(mesh, coarse, only_low, names, conf)
        self.assertTrue(np.all(out_far == head_idx))

        face, rim_label = srim.strip(mesh, coarse, made['coarse_label'], names, conf)
        self.assertGreater(int((rim_label == names.index('hat')).sum()), 30)
        self.assertTrue(np.all(rim_label[face.P[:, 2] < conf['garments']['hat']['brow']] == head_idx))

    def test_bake_empty_and_full_face_rim_blending(self):
        made, p = _SHARED['made'], _SHARED['p']
        out_dir = _SHARED['root'] / 'rim_out'
        made_no_rim = {**made, 'coarse_label': np.full_like(made['coarse_label'], made['names'].index(sparts.HEAD))}
        self.assertEqual(srim.bake(made_no_rim, out_dir), [])

        # Temporarily shrink existing Face MSK to 32x32 to exercise size-mismatch branch on save
        face_msk_path = core.map_path(p, 'MSK', True)
        orig_msk_bytes = face_msk_path.read_bytes()
        try:
            with Image.open(face_msk_path) as m_im:
                m_im.resize((32, 32)).save(face_msk_path)
            found = srim.bake(made, out_dir)
        finally:
            face_msk_path.write_bytes(orig_msk_bytes)

        self.assertEqual(found, ['hat'])
        with Image.open(core.map_path(p, 'D', True)) as im_o, \
                Image.open(out_dir / core.map_path(p, 'D', True).name) as im_n, \
                Image.open(out_dir / core.map_path(p, 'N', True).name) as im_norm, \
                Image.open(out_dir / core.map_path(p, 'MSK', True).name) as im_msk:
            d_orig, d_new = np.asarray(im_o.convert('RGB')), np.asarray(im_n.convert('RGB'))
            n_new, msk_new = np.asarray(im_norm.convert('RGB')), np.asarray(im_msk.convert('RGB'))
        self.assertGreater(float(np.abs(d_new[:16].astype('f') - d_orig[:16].astype('f')).mean()), 1.0)
        np.testing.assert_array_equal(d_new[-12:], d_orig[-12:])
        self.assertTrue(np.all(n_new[..., 2] > 128))
        self.assertEqual(int(msk_new[:8, 32, 0].min()), 0)


# =============================================================================
# 6. surface_look.py
# =============================================================================

class TestSurfaceLook(unittest.TestCase):
    def test_load_fallback_chain_sample_and_tile(self):
        p = _SHARED['p']
        empty_dir = _SHARED['root'] / 'look_empty'
        empty_dir.mkdir(exist_ok=True)
        custom = _SHARED['root'] / 'look_custom'
        custom.mkdir(exist_ok=True)
        Image.new('RGB', (16, 16), (255, 0, 0)).save(custom / core.map_path(p, 'D').name)

        self.assertAlmostEqual(float(slook.load(custom, p, 'D')[0, 0, 0]), 1.0, places=3)
        self.assertIsNotNone(slook.load(empty_dir, p, 'D'))
        map_d = core.map_path(p, 'D')
        saved_bytes = map_d.read_bytes()
        try:
            map_d.unlink()
            self.assertIsNotNone(slook.load(empty_dir, p, 'D'))  # Falls back to PINNED_STAGE
        finally:
            map_d.write_bytes(saved_bytes)
        self.assertIsNone(slook.load(empty_dir, p, 'NONEXISTENT'))

        grid = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], [[0.0, 1.0, 0.0], [1.0, 1.0, 0.0]]], dtype='f')
        np.testing.assert_allclose(slook.sample(grid, np.array([[0.5, 0.5]], 'f'))[0], [0.5, 0.5, 0.0], atol=1e-5)

        w_m, arr = slook.tile('Hemp', 'D', mm=2.0)
        self.assertAlmostEqual(w_m, 0.160, places=3)
        self.assertEqual(arr.shape, (32, 32, 3))
        self.assertGreater(float(arr.std()), 0.01)

    def test_surface_with_and_without_cls_weave_and_pbr_light(self):
        mesh, baked = _SHARED['mesh'], _SHARED['baked_dir']
        box = (-0.18, 0.90, 0.18, 1.75)

        hit_w, n_w, alb_w, rgh_w, met_w, ao_w = slook.surface(mesh, baked, 'front', box, 70)
        self.assertGreater(int(hit_w.sum()), 80)
        np.testing.assert_allclose(np.linalg.norm(n_w, axis=1), 1.0, atol=1e-4)
        self.assertTrue(np.all((rgh_w >= 0.1) & (rgh_w <= 1.0)))

        # Copy baked folder without CLS to verify weave-free path cleanly
        no_cls = _SHARED['root'] / 'baked_nocls'
        shutil.copytree(baked, no_cls, dirs_exist_ok=True)
        (no_cls / core.map_path(_SHARED['p'], 'CLS').name).unlink()
        hit_0, n_0, alb_0, _rgh_0, _met_0, _ao_0 = slook.surface(mesh, no_cls, 'front', box, 70)
        self.assertEqual(int(hit_0.sum()), int(hit_w.sum()))
        self.assertGreater(float(np.abs(n_w - n_0).mean()), 1e-4)
        self.assertGreater(float(np.abs(alb_w - alb_0).mean()), 1e-4)

        lit_l = slook.light('front', hit_w, n_w, alb_w, rgh_w, met_w, ao_w, azimuth=-60.0, ground=0.16)
        lit_r = slook.light('front', hit_w, n_w, alb_w, rgh_w, met_w, ao_w, azimuth=60.0, ground=0.16)
        np.testing.assert_allclose(lit_l[~hit_w][0], [0.16, 0.16, 0.16], atol=1e-5)
        self.assertGreater(float(np.abs(lit_l[hit_w] - lit_r[hit_w]).mean()), 0.01)
        lit_low_ao = slook.light('front', hit_w, n_w, alb_w, rgh_w, met_w, np.full_like(ao_w, 0.1), azimuth=-60.0)
        self.assertLess(float(lit_low_ao[hit_w].mean()), float(lit_l[hit_w].mean()))

    def test_look_pinned_copy_and_cli_main(self):
        p, baked = _SHARED['p'], _SHARED['baked_dir']
        folder = slook.pinned_copy(p)
        self.assertTrue((folder / core.map_path(p, 'D').name).is_file())
        self.assertEqual(slook.pinned_copy(p), folder)

        ims = slook.look(1, baked, 'front', (-0.18, 0.90, 0.18, 1.75), [-55.0, 55.0], scale=45, over=2)
        self.assertEqual(len(ims), 2)
        self.assertGreater(float(np.abs(np.asarray(ims[0], 'f') - np.asarray(ims[1], 'f')).mean()), 1.0)

        dest = _SHARED['root'] / 'look' / 'compare.jpg'
        argv = [
            'surface_look.py', str(dest), '--id', '1', '--maps', 'first', 'now', str(_SHARED['root'] / 'baked'),
            '--box', 'front:-0.18:1.0:0.18:1.75', '--lamps', '-55', '--scale', '35',
        ]
        with mock.patch.object(sys, 'argv', argv):
            slook.main()
        self.assertTrue(dest.is_file())
        with Image.open(dest) as out_im:
            self.assertGreater(out_im.width, 20)


# =============================================================================
# 7. surface_maps.py
# =============================================================================

class TestSurfaceMaps(unittest.TestCase):
    def test_refine_borders_neighbours_broad_curvature_and_bumps(self):
        mesh = _SHARED['mesh']
        coarse = satlas.Atlas(mesh, 32)
        fine = _SHARED['made']['atlas']
        c_lab = (coarse.P[:, 2] > 1.0).astype('i')
        f_lab = smaps.refine(coarse, c_lab, fine, 2)
        self.assertEqual(len(f_lab), len(fine.texel))
        self.assertGreater(float(f_lab[fine.P[:, 2] > 1.3].mean()), 0.95)
        self.assertLess(float(f_lab[fine.P[:, 2] < 0.7].mean()), 0.05)

        pts, a, b = smaps.borders(coarse, c_lab)
        self.assertGreater(len(pts), 12)
        self.assertTrue(np.all(a != b))
        tiny_lab = np.zeros(len(coarse.texel), dtype='i')
        tiny_lab[0] = 1
        pts_s, _, _ = smaps.borders(coarse, tiny_lab)
        self.assertLessEqual(len(pts_s), 12)

        near = smaps.neighbours(mesh)
        sm_n = smaps.broad(mesh, near, rounds=6)
        np.testing.assert_allclose(np.linalg.norm(sm_n, axis=1), 1.0, atol=1e-4)
        curv = smaps.curvature(mesh, near)
        self.assertTrue(np.all((curv >= -1.0) & (curv <= 1.0)) and float(curv.std()) > 0.01)

        mask = (mesh.v[:, 2] > 0.89) & (mesh.v[:, 2] < 0.96) & (mesh.v[:, 1] < -0.114)
        found = smaps.bumps(mesh, near, mask, least=0.0008)
        self.assertGreaterEqual(len(found), 1)
        self.assertLess(float(np.linalg.norm(found[0] - np.array([0.0, -0.122, 0.922]))), 0.012)

    def test_unstamp_old_weave_resize_and_bands_downsampled(self):
        p = _SHARED['p']
        yy, xx = np.meshgrid(np.linspace(0, 1, 32, endpoint=False), np.linspace(0, 1, 32, endpoint=False), indexing='ij')
        base = np.stack((0.4 + 0.08 * xx, 0.5 + 0.08 * yy, np.full_like(xx, 0.3)), -1).astype('f')
        tile = (np.sin(xx * 16.0 * np.pi) * np.cos(yy * 16.0 * np.pi))[:, :, None] * np.array([0.08, 0.08, 0.08], 'f')
        cleaned = smaps.unstamp(base + 0.7 * tile, tile, sigma=4.0)
        self.assertLess(float(np.mean((cleaned - base) ** 2)), float(np.mean((0.7 * tile) ** 2)) * 0.15)

        self.assertEqual(smaps.old_weave('D', 64).shape, (64, 64, 1))
        self.assertEqual(smaps.old_weave('N', 32).shape, (32, 32, 2))
        self.assertIs(smaps.resize(base, 32), base)
        self.assertEqual(smaps.resize(base, 16).shape, (16, 16, 3))

        # High texel density (0.08m quad at size=64 -> texel ~1.25mm -> k > 1 in bands.low)
        bone_names, heads, tails = _skeleton_bones()
        qv, qt, qu, qn, qs, qg = _grid_mesh(
            np.linspace(-0.04, 0.04, 5), np.linspace(1.10, 1.18, 5),
            lambda x, z: np.stack((x, np.full_like(x, -0.1), z), axis=-1),
            (0.02, 0.02, 0.98, 0.98), lambda x, _z: np.zeros(x.shape, 'i'),
        )
        np.savez(_SHARED['meshes'] / '04.npz', v=qv.astype('f'), tri=qt.astype('i'), uv=qu.astype('f'),
                 normal=qn, slot=qs, top=qg, bones=bone_names, head=heads, tail=tails, groups=np.array(bone_names))
        dense_atlas = satlas.Atlas(satlas.Mesh(4), 64)
        self.assertLess(float(np.median(dense_atlas.mm)), 2.5)
        fine, fold = smaps.bands(p, dense_atlas, np.zeros(len(dense_atlas.texel), 'i'), 1)
        self.assertEqual(len(fine), len(dense_atlas.texel))
        self.assertTrue(np.all(np.abs(fold) <= 0.8 + 1e-5))

    def test_spot_neighbour_gaps_rubbed_and_set_studs(self):
        mesh, atlas = _SHARED['mesh'], _SHARED['made']['coarse']
        rays = sparts.Rays(mesh)
        k_hit, rest = smaps.spot(rays, atlas, 'front 0.0 1.25 0.05 0.7')
        self.assertIsNotNone(k_hit)
        self.assertEqual(rest, [0.05, 0.7])
        real_look, calls = rays.look, {'n': 0}

        def _miss_once(view, pts):
            calls['n'] += 1
            return (np.array([], 'i'), np.zeros((0, 3), 'f')) if calls['n'] == 1 else real_look(view, pts)

        with mock.patch.object(rays, 'look', side_effect=_miss_once):
            k_fb, _ = smaps.spot(rays, atlas, 'front 0.0 1.25')
        self.assertIsNotNone(k_fb)
        self.assertIsNone(smaps.spot(rays, atlas, 'front 5.0 5.0')[0])

        P = np.array([[0.0, 0.0, 1.0], [0.0, 0.0, 1.5]], dtype='f')
        where = np.array([[0.0, 0.0, 1.005], [0.0, 0.0, 1.495]], dtype='f')
        gaps = smaps.neighbour_gaps(P, 1, np.array([1, 2, 3]), where, np.array([1, 1]), np.array([0, 2]))
        self.assertLess(float(gaps['over'][0]), 10.0)
        self.assertAlmostEqual(float(gaps['over'][1]), 99.0, places=3)
        self.assertLess(float(gaps['under'][1]), 10.0)

        rub = smaps.rubbed(atlas.P, atlas, [(k_hit, [0.05, 0.8]), (k_hit, [0.04]), (None, [0.05, 0.5])])
        self.assertAlmostEqual(float(rub[k_hit]), 0.8, places=4)
        self.assertLess(float(rub.min()), 0.1)

    def test_compose_write_bake_and_cli_main(self):
        p, out_dir = _SHARED['p'], _SHARED['baked_dir']
        log = _SHARED['compose_log']
        self.assertIn('garments', log)
        self.assertIn('ghost has no texels', log)
        self.assertIn('is off the garment', log)
        self.assertIn('studs', log)
        self.assertTrue((_SHARED['work'] / 'surface' / 'grain' / '01.npz').is_file())

        for tag in ('D', 'ORM', 'N', 'MSK', 'CLS'):
            self.assertTrue((out_dir / core.map_path(p, tag).name).is_file())
        with Image.open(out_dir / core.map_path(p, 'D').name) as f_d, \
                Image.open(out_dir / core.map_path(p, 'ORM').name) as f_orm, \
                Image.open(out_dir / core.map_path(p, 'N').name) as f_n, \
                Image.open(out_dir / core.map_path(p, 'CLS').name) as f_cls:
            d_img = np.asarray(f_d.convert('RGB'))
            orm_img = np.asarray(f_orm.convert('RGB'))
            n_img = np.asarray(f_n.convert('RGB'))
            cls_img = np.asarray(f_cls.convert('RGBA'))
        self.assertGreater(float(d_img.mean()), 20.0)
        self.assertGreater(float(d_img.std()), 15.0)
        self.assertGreater(int(orm_img[..., 2].max()), 150)
        self.assertEqual(int(orm_img[..., 2].min()), 0)
        self.assertTrue(np.all(n_img[..., 2] > 128))
        self.assertGreater(int(cls_img[..., 3].min()), 0)

        # bake() early return for person 2 (no garments) and full bake for person 1
        buf_b = io.StringIO()
        with contextlib.redirect_stdout(buf_b):
            smaps.bake(core.person(2))
        self.assertIn('has no garments', buf_b.getvalue())
        try:
            with mock.patch.object(smaps, 'compose', return_value=_SHARED['made']) as m_comp, \
                    contextlib.redirect_stdout(io.StringIO()):
                smaps.bake(p)
            m_comp.assert_called_once_with(p)
            self.assertTrue(core.map_path(p, 'CLS').is_file())
        finally:
            core.seed_maps(p, force=True)
            core.map_path(p, 'CLS').unlink(missing_ok=True)

        # CLI main() with --out (reusing fast size=32 compose)
        cli_out = _SHARED['root'] / 'cli_out'
        with mock.patch.object(sys, 'argv', ['surface_maps.py', '--ids', '1', '--size', '32', '--out', str(cli_out)]), \
                mock.patch.object(smaps, 'LABELS', 32), mock.patch.object(srim, 'COARSE', 32), \
                contextlib.redirect_stdout(io.StringIO()):
            smaps.main()
        self.assertTrue((cli_out / p.key / core.map_path(p, 'D').name).is_file())


if __name__ == '__main__':
    unittest.main()
