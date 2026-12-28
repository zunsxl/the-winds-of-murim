"""Self-contained pure-Python headless unit tests for tools/dcc/shuangjin_r2/.

Covers all 10 pure-Python modules with 100% synthetic in-memory / TemporaryDirectory
fixtures (zero Git LFS or repo asset reads):
- check_gltf.py
- check_head.py
- check_hair.py
- check_hair_maps.py
- check_khronos.py
- check_record.py
- sheet.py
- slot.py
- surface_palette.py
- engine/cameras.py
"""
from __future__ import annotations

import contextlib
import ctypes
import hashlib
import io
import json
import math
import os
from pathlib import Path
import runpy
import struct
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest import mock

import numpy as np
from PIL import Image

R2_DIR = Path(__file__).resolve().parent
ENGINE_DIR = R2_DIR / 'engine'
for _folder in (str(R2_DIR), str(ENGINE_DIR)):
    if _folder not in sys.path:
        sys.path.insert(0, _folder)

import audit_r2  # noqa: E402
import cameras  # noqa: E402
import check_gltf  # noqa: E402
import check_hair  # noqa: E402
import check_hair_maps  # noqa: E402
import check_head  # noqa: E402
import check_khronos  # noqa: E402
import core  # noqa: E402
import face_chart as fc  # noqa: E402
import face_eyes  # noqa: E402
import face_mouth  # noqa: E402
import hair_groom  # noqa: E402
import hair_maps  # noqa: E402
import hair_mesh  # noqa: E402
import sheet  # noqa: E402
import slot  # noqa: E402
import surface_palette as sp  # noqa: E402


class _SyncPool:
    """In-process ProcessPoolExecutor stand-in for deterministic fast CLI tests."""

    def __init__(self, *_args, **_kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def map(self, fn, iterable):
        return list(map(fn, iterable))


def _png_bytes(width: int, height: int, rgba=(120, 140, 160, 255)) -> bytes:
    buf = io.BytesIO()
    Image.new('RGBA', (width, height), rgba).save(buf, format='PNG')
    return buf.getvalue()


def _pack_glb(doc: dict, bin_data: bytes) -> bytes:
    json_raw = json.dumps(doc, separators=(',', ':')).encode('utf-8')
    json_pad = (4 - len(json_raw) % 4) % 4
    json_chunk = json_raw + b' ' * json_pad
    bin_pad = (4 - len(bin_data) % 4) % 4
    bin_chunk = bin_data + b'\x00' * bin_pad
    total = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    header = struct.pack('<4sII', b'glTF', 2, total)
    j_hdr = struct.pack('<I4s', len(json_chunk), b'JSON')
    b_hdr = struct.pack('<I4s', len(bin_chunk), b'BIN\0')
    return header + j_hdr + json_chunk + b_hdr + bin_chunk


class _GlbBuilder:
    """Builds compact synthetic glTF 2.0 binary documents for tests."""

    def __init__(self):
        self.buf = bytearray()
        self.views: list[dict] = []
        self.accessors: list[dict] = []

    def add_view(self, raw: bytes, stride: int | None = None, align: int = 4) -> int:
        if align > 1:
            pad = (align - len(self.buf) % align) % align
            self.buf.extend(b'\x00' * pad)
        offset = len(self.buf)
        self.buf.extend(raw)
        view: dict = {'buffer': 0, 'byteOffset': offset, 'byteLength': len(raw)}
        if stride is not None:
            view['byteStride'] = stride
        self.views.append(view)
        return len(self.views) - 1

    def add_accessor(
        self,
        arr: np.ndarray,
        comp_type: int,
        acc_type: str,
        *,
        with_bounds: bool = False,
        stride: int | None = None,
    ) -> int:
        raw = np.ascontiguousarray(arr).tobytes()
        view_idx = self.add_view(raw, stride=stride)
        acc: dict = {
            'bufferView': view_idx,
            'componentType': comp_type,
            'count': int(len(arr)),
            'type': acc_type,
        }
        if with_bounds:
            lo = np.min(arr, axis=0)
            hi = np.max(arr, axis=0)
            acc['min'] = lo.tolist() if np.ndim(lo) else [float(lo)]
            acc['max'] = hi.tolist() if np.ndim(hi) else [float(hi)]
        self.accessors.append(acc)
        return len(self.accessors) - 1

    def build_doc(
        self,
        *,
        meshes: list[dict],
        nodes: list[dict],
        skins: list[dict],
        materials: list[dict],
        textures: list[dict] | None = None,
        images: list[dict] | None = None,
        extensions_used: list[str] | None = None,
        scenes: list[dict] | None = None,
    ) -> tuple[dict, bytes]:
        doc: dict = {
            'asset': {'version': '2.0'},
            'buffers': [{'byteLength': len(self.buf)}],
            'bufferViews': self.views,
            'accessors': self.accessors,
            'meshes': meshes,
            'nodes': nodes,
            'skins': skins,
            'materials': materials,
            'textures': textures or [],
            'images': images or [],
            'scenes': scenes if scenes is not None else [{'nodes': [0]}],
        }
        if extensions_used is not None:
            doc['extensionsUsed'] = extensions_used
        return doc, bytes(self.buf)


def _make_clean_character_glb(
    path: Path,
    *,
    with_target: bool = True,
    with_png: bool = True,
    png_size: tuple[int, int] = (4, 4),
    uint_weights: bool = False,
    with_color: bool = True,
) -> tuple[dict, bytes]:
    b = _GlbBuilder()
    pos = np.array([[0.0, 0.0, 0.0], [0.1, 0.0, 0.0], [0.0, 0.1, 0.0]], dtype='<f4')
    nrm = np.array([[0.0, 0.0, 1.0], [0.0, 0.0, 1.0], [0.0, 0.0, 1.0]], dtype='<f4')
    tan = np.array([[1.0, 0.0, 0.0, 1.0], [1.0, 0.0, 0.0, 1.0], [1.0, 0.0, 0.0, -1.0]], dtype='<f4')
    uv = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]], dtype='<f4')
    jnt = np.array([[0, 0, 0, 0], [1, 0, 0, 0], [0, 1, 0, 0]], dtype='<u2')
    if uint_weights:
        wgt = np.array([[255, 0, 0, 0], [255, 0, 0, 0], [128, 127, 0, 0]], dtype='<u1')
        wgt_comp = 5121
    else:
        wgt = np.array([[1.0, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0], [0.5, 0.5, 0.0, 0.0]], dtype='<f4')
        wgt_comp = 5126
    idx = np.array([0, 1, 2], dtype='<u2')
    ibm = np.stack([np.eye(4, dtype='<f4'), np.eye(4, dtype='<f4')])
    attrs = {
        'POSITION': b.add_accessor(pos, 5126, 'VEC3', with_bounds=True),
        'NORMAL': b.add_accessor(nrm, 5126, 'VEC3'),
        'TANGENT': b.add_accessor(tan, 5126, 'VEC4'),
        'TEXCOORD_0': b.add_accessor(uv, 5126, 'VEC2'),
        'JOINTS_0': b.add_accessor(jnt, 5123, 'VEC4'),
        'WEIGHTS_0': b.add_accessor(wgt, wgt_comp, 'VEC4'),
    }
    if with_color:
        col = np.array([[0.2, 0.4, 0.6, 1.0]] * 3, dtype='<f4')
        attrs['COLOR_0'] = b.add_accessor(col, 5126, 'VEC4')
    prim: dict = {'attributes': attrs, 'indices': b.add_accessor(idx, 5123, 'SCALAR'), 'material': 0}
    mesh: dict = {'name': 'Hero_Body', 'primitives': [prim]}
    if with_target:
        delta = np.array([[0.0, 0.01, 0.0]] * 3, dtype='<f4')
        prim['targets'] = [{'POSITION': b.add_accessor(delta, 5126, 'VEC3')}]
        mesh['extras'] = {'targetNames': ['Blink']}
    ibm_acc = b.add_accessor(ibm.reshape(2, 16), 5126, 'MAT4')
    images, textures, mats, exts = [], [], [], []
    if with_png:
        img_view = b.add_view(_png_bytes(*png_size))
        images.append({'name': 'T_Base', 'mimeType': 'image/png', 'bufferView': img_view})
        textures.append({'source': 0})
        mats.append({
            'name': 'M_Hero',
            'pbrMetallicRoughness': {
                'baseColorTexture': {
                    'index': 0,
                    'extensions': {'KHR_texture_transform': {'texCoord': 0}},
                }
            },
            'extensions': {'KHR_materials_specular': {'specularTexture': {'index': 0}}},
        })
        exts = ['KHR_texture_transform', 'KHR_materials_specular']
    else:
        mats.append({'name': 'M_Hero'})
    nodes = [
        {'name': 'root', 'children': [1, 2], 'rotation': [0.0, 0.0, 0.0, 1.0]},
        {'name': 'head'},
        {'name': 'Hero_Body', 'mesh': 0, 'skin': 0},
    ]
    skins = [{'joints': [0, 1], 'inverseBindMatrices': ibm_acc}]
    doc, bin_bytes = b.build_doc(
        meshes=[mesh],
        nodes=nodes,
        skins=skins,
        materials=mats,
        textures=textures,
        images=images,
        extensions_used=exts or None,
    )
    raw = _pack_glb(doc, bin_bytes)
    path.write_bytes(raw)
    return doc, raw


def _make_box_tris(center: np.ndarray, half: np.ndarray) -> np.ndarray:
    """Outward-oriented closed box of 12 triangles around center with half-extents."""
    cx, cy, cz = center
    hx, hy, hz = half
    verts = np.array([
        [cx - hx, cy - hy, cz - hz], [cx + hx, cy - hy, cz - hz],
        [cx + hx, cy + hy, cz - hz], [cx - hx, cy + hy, cz - hz],
        [cx - hx, cy - hy, cz + hz], [cx + hx, cy - hy, cz + hz],
        [cx + hx, cy + hy, cz + hz], [cx - hx, cy + hy, cz + hz],
    ], dtype='d')
    faces = np.array([
        [0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4], [2, 3, 7], [2, 7, 6],
        [0, 4, 7], [0, 7, 3], [1, 2, 6], [1, 6, 5],
    ], dtype='i8')
    return verts[faces]


def _make_sphere_skin(center=(0.0, 1.6, 0.0), radius=0.1, n_az=20, n_el=12) -> tuple[np.ndarray, np.ndarray]:
    """Compact outward-facing sphere vertices and triangles in glTF Y-up metres."""
    az, el = np.meshgrid(np.linspace(0.0, 2.0 * np.pi, n_az), np.linspace(0.08, np.pi - 0.08, n_el))
    nx = np.sin(el) * np.cos(az)
    ny = np.cos(el)
    nz = np.sin(el) * np.sin(az)
    pts = np.stack((nx, ny, nz), axis=-1) * radius + np.asarray(center, dtype='d')
    verts = pts.reshape(-1, 3)
    grid = np.arange(n_el * n_az).reshape(n_el, n_az)
    a, b, c, d = grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]
    tri = np.concatenate([np.stack(f, axis=-1).reshape(-1, 3) for f in ((a, b, c), (a, c, d))])
    p = verts[tri]
    mid = p.mean(axis=1) - np.asarray(center, dtype='d')
    flip = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * mid).sum(axis=1) < 0.0
    tri[flip] = tri[flip, ::-1]
    return verts, tri


def _make_hair_card(
    kind: str = 'lock',
    rows: int = 7,
    lift=(-.3, 1.5, 2.0),
    *,
    center=(0.0, 1.6, 0.0),
    radius=0.1,
    across=1.0,
    start=0.8,
    length=0.04,
    reverse_uv: bool = False,
    outside_lane: bool = False,
    flip_winding: bool = False,
    collapse_uv: bool = False,
    soft_way: bool = False,
):
    rails = 3 if kind in ('base', 'beard', 'lip') else 2
    _, left, right, root_v, tip_v = next(ln for ln in check_hair.LANES if ln[0] == kind)
    if outside_lane:
        left, right, root_v, tip_v = 0.01, 0.95, 0.01, 0.95
    t = np.linspace(0.0, 1.0, rows)
    side = np.linspace(-0.5, 0.5, rails)
    down = start + t * length / radius
    ang = across + side * 0.006 / radius / np.sin(down)[:, None]
    nrm = np.stack((np.sin(down)[:, None] * np.cos(ang), np.broadcast_to(np.cos(down)[:, None], ang.shape),
                    np.sin(down)[:, None] * np.sin(ang)), axis=-1)
    far = radius + np.interp(t, np.linspace(0.0, 1.0, len(lift)), lift) / 1000.0
    xyz = (nrm * far[:, None, None] + np.asarray(center, dtype='d')).reshape(-1, 3)
    normals = nrm.reshape(-1, 3)
    if soft_way:
        v_param = np.interp(t, (0.0, 0.5, 1.0), (1.0, 0.25, 1.0))
    else:
        v_param = 1.0 - t if reverse_uv else t
    u, v = np.broadcast_arrays(np.linspace(left, right, rails), (root_v + (tip_v - root_v) * v_param)[:, None])
    uv = np.stack((u, v), axis=-1).reshape(-1, 2).copy()
    if collapse_uv:
        uv[1] = uv[0]
    n = np.arange(rows * rails).reshape(rows, rails)
    a, b, c, d = n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]
    tri = np.concatenate([np.stack(f, axis=-1).reshape(-1, 3) for f in ((a, b, c), (a, c, d))])
    p = xyz[tri]
    if (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * normals[tri[:, 0]]).sum() < 0.0:
        tri = tri[:, ::-1]
    if flip_winding:
        tri = tri[:, ::-1]
    return xyz, uv, normals, tri


def _write_hair_glb(
    path: Path,
    skin_verts: np.ndarray,
    skin_tri: np.ndarray,
    cards: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]],
    *,
    body_mesh_name: str = 'SK_SJ2_02_Pilot_Body',
    body_mat_name: str = 'M_SJ2_Pilot',
    hair_mat_name: str = 'M_SJ2_Hair',
    neck_y: float | None = None,
    include_body: bool = True,
    include_hair: bool = True,
    five_influences: bool = False,
) -> Path:
    b = _GlbBuilder()
    mats, meshes, nodes = [], [], []
    if include_body:
        mats.append({'name': body_mat_name})
        b_pos = b.add_accessor(skin_verts.astype('<f4'), 5126, 'VEC3', with_bounds=True)
        b_idx = b.add_accessor(skin_tri.astype('<u2').ravel(), 5123, 'SCALAR')
        meshes.append({
            'name': body_mesh_name,
            'primitives': [{'attributes': {'POSITION': b_pos}, 'indices': b_idx, 'material': 0}],
        })
        nodes.append({'name': body_mesh_name, 'mesh': 0})
    if include_hair:
        mat_idx = len(mats)
        mats.append({'name': hair_mat_name})
        base = np.cumsum([0] + [len(c[0]) for c in cards])
        xyz = np.vstack([c[0] for c in cards]).astype('<f4')
        uv = np.vstack([c[1] for c in cards]).astype('<f4')
        nrm = np.vstack([c[2] for c in cards]).astype('<f4')
        tri = np.vstack([c[3] + off for c, off in zip(cards, base)]).astype('<u2').ravel()
        wgt = np.tile(np.array([1.0, 0.0, 0.0, 0.0], dtype='<f4'), (len(xyz), 1))
        attrs = {
            'POSITION': b.add_accessor(xyz, 5126, 'VEC3', with_bounds=True),
            'TEXCOORD_0': b.add_accessor(uv, 5126, 'VEC2'),
            'NORMAL': b.add_accessor(nrm, 5126, 'VEC3'),
            'WEIGHTS_0': b.add_accessor(wgt, 5126, 'VEC4'),
        }
        if five_influences:
            jnt = np.zeros((len(xyz), 4), dtype='<u2')
            attrs['JOINTS_1'] = b.add_accessor(jnt, 5123, 'VEC4')
        meshes.append({
            'name': 'SK_Hair',
            'primitives': [{'attributes': attrs, 'indices': b.add_accessor(tri, 5123, 'SCALAR'), 'material': mat_idx}],
        })
        nodes.append({'name': 'SK_Hair', 'mesh': len(meshes) - 1})
    skins = []
    if neck_y is not None:
        joint_idx = len(nodes)
        nodes.append({'name': 'neck_01'})
        mat = np.eye(4, dtype='<f4')
        mat[1, 3] = neck_y
        inv_bind = np.linalg.inv(mat).T.astype('<f4').reshape(1, 16)
        skins.append({'joints': [joint_idx], 'inverseBindMatrices': b.add_accessor(inv_bind, 5126, 'MAT4')})
    doc, bin_bytes = b.build_doc(
        meshes=meshes,
        nodes=nodes or [{'name': 'empty'}],
        skins=skins,
        materials=mats or [{'name': 'M_Empty'}],
        scenes=[{'nodes': [0]}],
    )
    path.write_bytes(_pack_glb(doc, bin_bytes))
    return path


def _make_synth_head_body(
    p,
    *,
    nose=(0.0, -0.10, 1.50),
    joint=(0.0, 0.0, 1.52),
    face_slot: bool = True,
    with_eyes: bool = True,
    with_mouth: bool = True,
    with_garment: bool = True,
) -> SimpleNamespace:
    """Compact synthetic Blender-space head body covering eyes, lips, cheeks, crown, nape & throat."""
    nose_arr = np.asarray(nose, dtype='d')
    unit = getattr(p, 'height', 1.65) * fc.WINDOW / fc.UNITS
    nx, ny = 15, 17
    xs = np.linspace(45.0, 211.0, nx)
    ys = np.linspace(30.0, 240.0, ny)
    gx, gy = np.meshgrid(xs, ys)
    # Gently curved front face shell so depth stays in [0, 35] chart units
    gd = 8.0 + 0.0018 * ((gx - 128.0) ** 2 + (gy - 128.0) ** 2)
    q = np.stack((gx, gy, gd), axis=-1).reshape(-1, 3)
    # Add throat row below chin (y=265) and back-of-head crown patch (depth=220)
    v_front = np.stack((q[:, 0] - 128.0, q[:, 2], 128.0 - q[:, 1]), axis=-1) * unit + nose_arr
    idx_grid = np.arange(nx * ny).reshape(ny, nx)
    a, b_i, c, d = idx_grid[:-1, :-1], idx_grid[:-1, 1:], idx_grid[1:, 1:], idx_grid[1:, :-1]
    tri_front = np.concatenate([np.stack(f, axis=-1).reshape(-1, 3) for f in ((a, b_i, c), (a, c, d))])
    # Outward normals face -Y in Blender space (towards the viewer)
    pts = v_front[tri_front]
    if np.cross(pts[:, 1] - pts[:, 0], pts[:, 2] - pts[:, 0])[:, 1].mean() > 0.0:
        tri_front = tri_front[:, ::-1]
    uv_v = np.stack(((q[:, 0] - 45.0) / 166.0 * 0.8 + 0.1, (240.0 - q[:, 1]) / 210.0 * 0.8 + 0.1), axis=-1)
    uv_tri = uv_v[tri_front]
    share = np.where(q[:, 1] > 218.0, 0.15, 1.0)
    face_mask = np.full(len(tri_front), face_slot, dtype=bool)
    rest: dict[str, np.ndarray] = {}
    if with_eyes and p.i in fc.LANDMARKS:
        eyes = face_eyes.measure(p.i, {})
        head_tmp = fc.Head(p, v_front, tri_front, uv_tri, face_mask, nose_arr)
        boxes = []
        for eye in eyes:
            rim_c = face_eyes.rim(eye).mean(axis=0)
            c_world = head_tmp.to_world(np.array([rim_c[0], rim_c[1], 14.0]))
            boxes.append(_make_box_tris(c_world, np.array([0.018, 0.018, 0.018])))
        rest['Eyes'] = np.vstack(boxes)
    if with_mouth:
        head_tmp = fc.Head(SimpleNamespace(i=p.i, height=getattr(p, 'height', 1.65)), v_front, tri_front, uv_tri, face_mask, nose_arr)
        m_world = head_tmp.to_world(np.array([128.0, 185.0, 22.0]))
        rest['Mouth'] = _make_box_tris(m_world, np.array([0.02, 0.015, 0.01]))
    if with_garment:
        throat_pts = v_front[share < 0.5]
        g_center = throat_pts[len(throat_pts) // 2] + np.array([0.0, -0.002, 0.0])
        rest['Garments'] = _make_box_tris(g_center, np.array([0.005, 0.005, 0.005]))
    return SimpleNamespace(
        v=v_front,
        tri=tri_front,
        uv=uv_tri,
        face=face_mask,
        share=share,
        joint=np.asarray(joint, dtype='d'),
        rest=rest,
    )


def _write_head_glb(
    path: Path,
    body: SimpleNamespace,
    key: str,
    *,
    named_body: bool = True,
    body_mat_prefix: str = 'M_SJ2',
    body_suffix: str = '_Face',
) -> Path:
    """Serialize a SimpleNamespace head body to GLB in glTF Y-up coords for check_head.read()."""
    b = _GlbBuilder()
    # Blender (x, y, z) -> glTF (x, z, -y)
    to_gltf = lambda pts: np.stack((pts[:, 0], pts[:, 2], -pts[:, 1]), axis=-1).astype('<f4')
    # Per-corner unrolled vertices so per-corner UV roundtrips faithfully
    tri_flat = body.tri.ravel()
    pos_g = to_gltf(body.v[tri_flat])
    uv_g = body.uv.reshape(-1, 2).copy().astype('<f4')
    uv_g[:, 1] = 1.0 - uv_g[:, 1]
    jnt = np.zeros((len(pos_g), 4), dtype='<u2')
    wgt = np.zeros((len(pos_g), 4), dtype='<f4')
    wgt[:, 0] = body.share[tri_flat].astype('<f4')
    wgt[:, 1] = 1.0 - wgt[:, 0]
    jnt[:, 1] = 1
    idx = np.arange(len(pos_g), dtype='<u2')
    mats = [{'name': f'{body_mat_prefix}_{key}{body_suffix}'}]
    body_mesh = {
        'name': f'SK_{key}_Body' if named_body else f'SK_{key}',
        'primitives': [{
            'attributes': {
                'POSITION': b.add_accessor(pos_g, 5126, 'VEC3', with_bounds=True),
                'TEXCOORD_0': b.add_accessor(uv_g, 5126, 'VEC2'),
                'JOINTS_0': b.add_accessor(jnt, 5123, 'VEC4'),
                'WEIGHTS_0': b.add_accessor(wgt, 5126, 'VEC4'),
            },
            'indices': b.add_accessor(idx, 5123, 'SCALAR'),
            'material': 0,
        }],
    }
    meshes = [body_mesh]
    nodes = [{'name': 'head'}, {'name': 'neck_01'}, {'name': body_mesh['name'], 'mesh': 0, 'skin': 0}]
    for part_name, tris in body.rest.items():
        mat_idx = len(mats)
        mats.append({'name': f'M_SJ2_{part_name}'})
        p_g = to_gltf(tris.reshape(-1, 3))
        p_idx = np.arange(len(p_g), dtype='<u2')
        meshes.append({
            'name': f'SK_{key}_{part_name}',
            'primitives': [{
                'attributes': {'POSITION': b.add_accessor(p_g, 5126, 'VEC3', with_bounds=True)},
                'indices': b.add_accessor(p_idx, 5123, 'SCALAR'),
                'material': mat_idx,
            }],
        })
        nodes.append({'name': f'SK_{key}_{part_name}', 'mesh': len(meshes) - 1, 'skin': 0})
    jx, jy, jz = body.joint
    head_mat = np.eye(4, dtype='<f4')
    head_mat[:3, 3] = [jx, jz, -jy]
    ibms = np.stack([np.linalg.inv(head_mat).T, np.eye(4, dtype='<f4')]).reshape(2, 16)
    skins = [{'joints': [0, 1], 'inverseBindMatrices': b.add_accessor(ibms, 5126, 'MAT4')}]
    doc, bin_bytes = b.build_doc(meshes=meshes, nodes=nodes, skins=skins, materials=mats, scenes=[{'nodes': [0]}])
    path.write_bytes(_pack_glb(doc, bin_bytes))
    return path


# =============================================================================
# 1. surface_palette.py
# =============================================================================

class TestSurfacePalette(unittest.TestCase):
    def test_linear_and_lab_roundtrip(self):
        dark = sp.linear('00050a')
        self.assertAlmostEqual(float(dark[0]), 0.0, places=7)
        self.assertAlmostEqual(float(dark[1]), (5 / 255.0) / 12.92, places=6)
        bright = sp.linear('80c0ff')
        self.assertAlmostEqual(float(bright[2]), 1.0, places=6)
        self.assertGreater(float(bright[0]), 0.2)

        samples = np.array([
            [0.0, 0.0, 0.0],
            [0.002, 0.001, 0.003],
            [0.18, 0.18, 0.18],
            [0.6, 0.15, 0.1],
            [0.1, 0.5, 0.25],
            [1.0, 1.0, 1.0],
        ], dtype='d')
        converted = sp.lab(samples)
        self.assertAlmostEqual(float(converted[0, 0]), 0.0, delta=0.05)
        self.assertAlmostEqual(float(converted[-1, 0]), 100.0, delta=0.1)
        back = sp.from_lab(converted)
        np.testing.assert_allclose(back, samples, atol=1e-4)

    def test_lift_lifted_and_own(self):
        # Dark chromatic cloth gains lightness (~+7.5) and chroma, capped at 28
        dark_red = np.array([0.04, 0.01, 0.01], dtype='d')
        l0 = sp.lab(dark_red)
        l1 = sp.lab(sp.lift(dark_red, amount=1.0, rich=1.0))
        l_muted = sp.lab(sp.lift(dark_red, amount=1.0, rich=0.1))
        self.assertGreater(l1[0], l0[0] + 4.0)
        self.assertGreater(math.hypot(l1[1], l1[2]), math.hypot(l0[1], l0[2]))
        self.assertLessEqual(math.hypot(l_muted[1], l_muted[2]), math.hypot(l1[1], l1[2]))

        # Neutral dark grey stays neutral (chroma ~0)
        grey = np.array([0.02, 0.02, 0.02], dtype='d')
        lg = sp.lab(sp.lift(grey, amount=1.0))
        self.assertGreater(lg[0], sp.lab(grey)[0] + 5.0)
        self.assertLess(math.hypot(lg[1], lg[2]), 0.1)

        # Pale dye (L > 50) is unchanged by lift
        pale = np.array([0.6, 0.55, 0.5], dtype='d')
        np.testing.assert_allclose(sp.lift(pale, amount=1.0), pale, atol=1e-4)

        # lifted() respects TAKES, custom settings, and zero amount
        cfg = {'lift': 0.8, 'rich': 0.5, 'pieces': {'outer': {'lift': 0.3, 'rich': 0.2}}}
        hemp = sp.lifted(dark_red, 'hemp', cfg)
        leather = sp.lifted(dark_red, 'leather', cfg)
        bronze = sp.lifted(dark_red, 'bronze', cfg)
        self.assertEqual(hemp.dtype, np.float32)
        self.assertGreater(float(hemp.mean()), float(leather.mean()))
        np.testing.assert_allclose(bronze, dark_red.astype('f'), atol=1e-6)
        np.testing.assert_allclose(sp.lifted(dark_red, 'hemp', {'lift': 0.0}), dark_red.astype('f'), atol=1e-6)

        self.assertEqual(sp.own(cfg, 'outer robe')['lift'], 0.3)
        self.assertEqual(sp.own(cfg, 'inner sash')['lift'], 0.8)

    def test_slot_classification_and_quiet(self):
        self.assertEqual(sp.slot('M_SJ_Bronze', 'ring', [0.2, 0.2, 0.2]), 'Iron')
        self.assertEqual(sp.slot('M_SJ_Bronze', 'bell', [0.55, 0.32, 0.08]), 'Bronze')
        self.assertEqual(sp.slot('M_SJ_Hide', 'celadon spout', [0.2, 0.3, 0.2]), 'Ceramic')
        self.assertEqual(sp.slot('M_SJ_Hide', 'lacquer case', [0.2, 0.1, 0.1]), 'Lacquer')
        self.assertEqual(sp.slot('M_SJ_Hide', 'boot strap', [0.2, 0.1, 0.1]), 'Leather')
        self.assertEqual(sp.slot('M_SJ_Ramie', 'braid cord', [0.3, 0.3, 0.2]), 'Rope')
        self.assertEqual(sp.slot('M_SJ_Ramie', 'red tassel', [0.4, 0.1, 0.1]), 'Silk')
        self.assertEqual(sp.slot('M_SJ_Ramie', 'cargo manifest', [0.7, 0.65, 0.6]), 'Linen')
        self.assertEqual(sp.slot('M_SJ_Ramie', 'work tunic', [0.3, 0.3, 0.3]), 'Hemp')
        self.assertEqual(sp.slot('M_SJ_Damask', 'collar', [0.2, 0.2, 0.3]), 'Silk')
        self.assertEqual(sp.slot('M_SJ_Timber', 'pole', [0.3, 0.2, 0.1]), 'Timber')
        self.assertEqual(sp.slot('M_SJ_Unknown', 'item', [0.3, 0.3, 0.3]), 'Hemp')

        bright_cloth = np.array([[0.8, 0.15, 0.1], [0.75, 0.2, 0.12], [0.85, 0.1, 0.08]], dtype='d')
        q_lacquer = sp.quiet(bright_cloth, 'Lacquer', strength=1.0)
        q_default = sp.quiet(bright_cloth, 'UnknownSlot', strength=0.5)
        self.assertEqual(q_lacquer.dtype, np.float32)
        self.assertLess(float(sp.lab(q_lacquer)[:, 0].mean()), float(sp.lab(bright_cloth)[:, 0].mean()))
        self.assertLess(float(sp.lab(q_default)[:, 0].mean()), float(sp.lab(bright_cloth)[:, 0].mean()))

        target = np.array([0.08, 0.12, 0.2], dtype='d')
        recolored = sp.quiet(bright_cloth, 'Hemp', target=target)
        np.testing.assert_allclose(np.median(sp.lab(recolored), axis=0), sp.lab(target), atol=0.5)


# =============================================================================
# 2. engine/cameras.py
# =============================================================================

class TestEngineCameras(unittest.TestCase):
    def setUp(self):
        self.marks = {
            'height_cm': 175.0,
            'nose': (0.0, 10.0, 152.0),
            'hand_l': (35.0, 4.0, 88.0),
            'hand_r': (-35.0, 4.0, 88.0),
        }

    def test_orbit_and_game_cameras(self):
        c1 = cameras.orbit((0.0, 0.0, 100.0), 2.0, 0.0, 0.0, (1440, 1440), span=1.0)
        self.assertEqual(c1['at'], [0.0, 200.0, 100.0])
        self.assertEqual(c1['yaw'], -90.0)
        self.assertEqual(c1['pitch'], 0.0)
        self.assertAlmostEqual(c1['lens'], math.degrees(2 * math.atan(0.25)), places=3)

        c2 = cameras.orbit((10.0, 20.0, 50.0), 3.0, 90.0, 15.0, (800, 600), lens=50.0)
        self.assertEqual(c2['lens'], 50.0)
        self.assertEqual(c2['pitch'], -15.0)
        self.assertGreater(c2['at'][0], 10.0)
        self.assertGreater(c2['at'][2], 50.0)

        g_full = cameras.game(4.0)
        self.assertEqual(g_full['lens'], cameras.GAME_LENS)
        self.assertEqual(g_full['size'], list(cameras.GAME_FRAME))
        g_crop = cameras.game(4.0, aside=0.0, width=768)
        self.assertLess(g_crop['lens'], cameras.GAME_LENS)
        self.assertEqual(g_crop['size'], [768, 1440])

    def test_hair_view_and_all_named_views(self):
        # Mirror, pole, brim, and beard/length branches in hair_view
        h_norm = cameras.view('hair', 1, self.marks)
        h_mirror = cameras.view('hair', 7, self.marks)
        self.assertNotEqual(h_norm['at'][0], h_mirror['at'][0])
        h_pole_side = cameras.view('hair_side', 24, self.marks)
        h_mir_side = cameras.view('hair_side', 7, self.marks)
        self.assertGreater(h_pole_side['at'][0], 0.0)
        self.assertLess(h_mir_side['at'][0], 0.0)
        h_brim = cameras.view('hair', 2, self.marks)
        self.assertEqual(h_brim['pitch'], 3.0)
        for pid in (3, 9, 25):
            cam = cameras.view('hair_back', pid, self.marks)
            self.assertEqual(cam['size'], [1440, 1440])

        # Every named view branch
        self.assertGreater(cameras.view('portrait', 24, self.marks)['at'][0], -500.0)
        p_brim = cameras.view('portrait', 2, self.marks)
        p_plain = cameras.view('portrait', 7, self.marks)
        self.assertGreater(p_brim['lens'], p_plain['lens'])

        for name in (
            'face', 'face_l', 'face_r', 'face_34', 'eyes',
            'hand_l', 'hand_r', 'torso', 'torso_back', 'legs',
            'spot_22_50', 'turn_90', 'shoulder_2m', 'shoulder_6m',
            'group_2m', 'group_6m', 'walk', 'game_5',
        ):
            cam = cameras.view(name, 10, self.marks)
            self.assertIn('at', cam)
            self.assertEqual(len(cam['size']), 2)

        with self.assertRaises(ValueError):
            cameras.view('unknown_angle', 1, self.marks)

    def test_level_places_group_and_person_box(self):
        self.assertEqual([cameras.level(d) for d in (2.0, 5.0, 7.9, 8.0, 15.0)], [0, 1, 1, 2, 2])

        p3 = cameras.places(3)
        self.assertEqual(len(p3), 3)
        self.assertTrue(all(y == 0.0 for _, y in p3))
        p6 = cameras.places(6)
        self.assertEqual(len(p6), 6)
        self.assertTrue(any(y == -115.0 for _, y in p6))
        p6_line = cameras.places(6, line=True)
        self.assertTrue(all(y == 0.0 for _, y in p6_line))

        g_row = cameras.group(6, line=False)
        g_line = cameras.group(6, line=True)
        self.assertEqual(g_line['metres'], 6.4)
        self.assertGreaterEqual(g_row['metres'], 6.0)

        cam = cameras.game(3.0, aside=0.0)
        scale = cameras.pixels_per_cm(cam)
        self.assertGreater(scale, 0.0)
        box = cameras.person_box(cam, 175.0)
        self.assertEqual(len(box), 4)
        self.assertLess(box[0], box[2])
        self.assertLess(box[1], box[3])
        self.assertGreaterEqual(box[0], 0)
        self.assertLessEqual(box[2], cam['size'][0])


# =============================================================================
# 3. sheet.py
# =============================================================================

class TestSheet(unittest.TestCase):
    def test_load_sheet_and_cli(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            img_a = base / 'a.png'
            img_b = base / 'b.png'
            img_c = base / 'c.png'
            # Transparent left half, red opaque right half
            rgba = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
            for x in range(32, 64):
                for y in range(64):
                    rgba.putpixel((x, y), (220, 40, 30, 255))
            rgba.save(img_a)
            Image.new('RGB', (48, 32), (30, 180, 50)).save(img_b)
            Image.new('RGB', (32, 48), (40, 60, 210)).save(img_c)

            loaded = sheet.load(img_a, size=32, ground=(100, 110, 120))
            self.assertEqual(loaded.size, (32, 32))
            self.assertEqual(loaded.getpixel((4, 16)), (100, 110, 120))
            self.assertGreater(loaded.getpixel((28, 16))[0], 200)

            dest = base / 'out' / 'grid.jpg'
            sheet.sheet([('Red', img_a), ('Green', img_b), ('Blue', img_c)], dest, size=32, columns=2)
            self.assertTrue(dest.is_file())
            with Image.open(dest) as out_im:
                self.assertEqual(out_im.width, 64)
                # Empty 4th cell (bottom-right) has dark sheet ground (22, 26, 28)
                px = out_im.getpixel((out_im.width - 4, out_im.height - 4))
                self.assertLess(max(px), 45)

            cli_dest = base / 'cli_grid.jpg'
            argv = ['sheet.py', str(cli_dest), '--size', '32', '--columns', '2', f'First={img_a}', str(img_b)]
            with mock.patch.object(sys, 'argv', argv):
                runpy.run_path(str(R2_DIR / 'sheet.py'), run_name='__main__')
            self.assertTrue(cli_dest.is_file())


# =============================================================================
# 4. check_gltf.py
# =============================================================================

class TestCheckGltf(unittest.TestCase):
    def test_clean_glb_and_uint_weights(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / 'clean.glb'
            _make_clean_character_glb(p1, with_target=True, with_png=True, png_size=(4, 4), uint_weights=False)
            res = check_gltf.check(p1)
            self.assertEqual(res['errors'], [])
            self.assertEqual(res['warnings'], [])
            self.assertEqual(res['joints'], 2)
            self.assertEqual(res['vertices'], 3)
            self.assertEqual(res['triangles'], 1)
            self.assertEqual(res['images'], {'T_Base': [4, 4]})

            p2 = Path(td) / 'uint_npot.glb'
            _make_clean_character_glb(p2, with_target=False, with_png=True, png_size=(3, 5), uint_weights=True)
            res2 = check_gltf.check(p2)
            self.assertEqual(res2['errors'], [])
            self.assertTrue(any('power of two' in w for w in res2['warnings']))

            # CLI __main__ path: clean exits False, broken exits True
            buf = io.StringIO()
            with mock.patch.object(sys, 'argv', ['check_gltf.py', str(p1)]), contextlib.redirect_stdout(buf):
                with self.assertRaises(SystemExit) as cm:
                    runpy.run_path(str(R2_DIR / 'check_gltf.py'), run_name='__main__')
            self.assertEqual(cm.exception.code, False)
            self.assertIn('clean.glb', buf.getvalue())

    def test_load_errors_and_accessor_edge_cases(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'bad.glb'
            p.write_bytes(b'NOPE' + b'\x00' * 24)
            res = check_gltf.check(p)
            self.assertEqual(res['errors'], ['Bad GLB header'])

            # Bad JSON chunk kind
            bad_json = struct.pack('<4sIII4s', b'glTF', 2, 24, 4, b'NOPE') + b'    '
            p.write_bytes(bad_json)
            with self.assertRaisesRegex(ValueError, 'Bad JSON chunk'):
                check_gltf.load(p)

            # Bad binary chunk kind
            j = b'{}  '
            bad_bin = struct.pack('<4sIII4s', b'glTF', 2, 28 + len(j), len(j), b'JSON') + j + struct.pack('<I4s', 0, b'NOPE')
            p.write_bytes(bad_bin)
            with self.assertRaisesRegex(ValueError, 'Bad binary chunk'):
                check_gltf.load(p)

        # Accessor: without bufferView, sparse valid + sparse invalid, out-of-bounds, unaligned, NaN, wrong min/max
        b = _GlbBuilder()
        sparse_idx_view = b.add_view(np.array([0, 2], dtype='<u2').tobytes())
        sparse_val_view = b.add_view(np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], dtype='<f4').tobytes())
        bad_sparse_idx_view = b.add_view(np.array([2, 1], dtype='<u2').tobytes())
        nan_view = b.add_view(np.array([[float('nan'), 0.0, 0.0]], dtype='<f4').tobytes())
        # Deliberately unaligned offset (1 byte into view)
        unaligned_view = b.add_view(b'\x00' + np.array([[1.0, 2.0, 3.0]], dtype='<f4').tobytes())
        doc = {
            'bufferViews': b.views,
            'accessors': [
                {
                    'componentType': 5126, 'count': 3, 'type': 'VEC3',
                    'sparse': {
                        'count': 2,
                        'indices': {'bufferView': sparse_idx_view, 'componentType': 5123},
                        'values': {'bufferView': sparse_val_view},
                    },
                    'min': [0.0, 0.0, 0.0], 'max': [4.0, 5.0, 6.0],
                },
                {
                    'componentType': 5126, 'count': 3, 'type': 'VEC3',
                    'sparse': {
                        'count': 2,
                        'indices': {'bufferView': bad_sparse_idx_view, 'componentType': 5123},
                        'values': {'bufferView': sparse_val_view},
                    },
                },
                {'bufferView': nan_view, 'componentType': 5126, 'count': 5, 'type': 'VEC3'},
                {'bufferView': nan_view, 'componentType': 5126, 'count': 1, 'type': 'VEC3', 'min': [9.0, 0.0, 0.0]},
                {'bufferView': unaligned_view, 'byteOffset': 1, 'componentType': 5126, 'count': 1, 'type': 'VEC3'},
            ],
        }
        buf = memoryview(bytes(b.buf))
        r = check_gltf.Report()
        out0 = check_gltf.accessor(doc, buf, 0, r)
        np.testing.assert_allclose(out0[0], [1.0, 2.0, 3.0])
        np.testing.assert_allclose(out0[1], [0.0, 0.0, 0.0])
        np.testing.assert_allclose(out0[2], [4.0, 5.0, 6.0])
        self.assertEqual(r.errors, [])

        check_gltf.accessor(doc, buf, 1, r)
        self.assertIsNone(check_gltf.accessor(doc, buf, 2, r))
        check_gltf.accessor(doc, buf, 3, r)
        check_gltf.accessor(doc, buf, 4, r)
        joined = '\n'.join(r.errors)
        self.assertIn('bad sparse indices', joined)
        self.assertIn('runs past its buffer view', joined)
        self.assertIn('is not finite', joined)
        self.assertIn('wrong min', joined)
        self.assertIn('is not aligned', joined)

    def test_primitive_container_nodes_materials_images_faults(self):
        # Build a deliberately broken GLB hitting every check_gltf error/warning branch
        b = _GlbBuilder()
        pos = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 1.0, 0.0]], dtype='<f4')
        nrm = np.array([[0.0, 0.0, 2.0]] * 4, dtype='<f4')  # non-unit
        tan = np.array([[0.0, 0.0, 2.0, 0.5]] * 4, dtype='<f4')  # non-unit, bad handedness, leans on normal
        uv = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]], dtype='<f4')  # length mismatch (3 != 4)
        jnt = np.array([[0, 5, 0, 0]] * 4, dtype='<u2')  # joint 5 out of range + nonzero joint w/ zero weight
        wgt = np.array([[-0.2, 0.0, 0.0, 0.0]] * 4, dtype='<f4')  # negative & sum != 1
        col = np.array([[1.5, -0.1, 0.5, 1.0]] * 4, dtype='<f4')  # color out of [0,1]
        idx = np.array([0, 0, 255], dtype='<u1')  # repeated corner + restart value 255 + unused verts
        bad_target = np.zeros((2, 3), dtype='<f4')
        bad_ibm = np.zeros((1, 16), dtype='<f4')
        bad_png_view = b.add_view(b'NOTAPNG!' + b'\x00' * 20)
        attrs = {
            'POSITION': b.add_accessor(pos, 5126, 'VEC3', with_bounds=False),
            'NORMAL': b.add_accessor(nrm, 5126, 'VEC3'),
            'TANGENT': b.add_accessor(tan, 5126, 'VEC4'),
            'TEXCOORD_0': b.add_accessor(uv, 5126, 'VEC2'),
            'JOINTS_0': b.add_accessor(jnt, 5123, 'VEC4'),
            'JOINTS_1': b.add_accessor(jnt, 5123, 'VEC4'),
            'WEIGHTS_0': b.add_accessor(wgt, 5126, 'VEC4'),
            'COLOR_0': b.add_accessor(col, 5126, 'VEC4'),
        }
        prim0 = {
            'attributes': attrs,
            'indices': b.add_accessor(idx, 5121, 'SCALAR'),
            'material': 0,
            'targets': [{'POSITION': b.add_accessor(bad_target, 5126, 'VEC3')}],
        }
        prim1 = {
            'attributes': {'POSITION': attrs['POSITION']},
            'indices': b.add_accessor(np.array([0, 1, 2], dtype='<u2'), 5123, 'SCALAR'),
        }
        ibm_acc = b.add_accessor(bad_ibm, 5126, 'MAT4')
        doc, bin_bytes = b.build_doc(
            meshes=[{'name': 'Broken', 'primitives': [prim0, prim1]}],
            nodes=[
                {'name': 'n0', 'children': [1], 'rotation': [1.0, 1.0, 0.0, 0.0]},
                {'name': 'n1', 'children': [0, 2]},  # cycle 0<->1 & shared child
                {'name': 'n2', 'mesh': 0},  # unbound mesh + second parent below
                {'name': 'n3', 'children': [2]},
            ],
            skins=[{'joints': [0, 1], 'inverseBindMatrices': ibm_acc}, {'joints': [0], 'inverseBindMatrices': ibm_acc}],
            materials=[{
                'name': 'BadMat',
                'alphaMode': 'BOGUS',
                'alphaCutoff': 0.5,
                'pbrMetallicRoughness': {'baseColorTexture': {'index': 5, 'texCoord': 1}},
                'extensions': {'KHR_materials_specular': {}},
            }],
            textures=[{'source': 0}],
            images=[
                {'name': 'ExtImg', 'uri': 'a.png'},
                {'name': 'BadPng', 'mimeType': 'image/png', 'bufferView': bad_png_view},
            ],
            extensions_used=['UNKNOWN_EXT', 'KHR_texture_transform'],
            scenes=[{'nodes': [1]}],
        )
        doc['asset']['version'] = '1.0'
        doc['buffers'] = [{'byteLength': len(bin_bytes) + 10, 'uri': 'ext.bin'}, {'byteLength': 4}]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'broken.glb'
            p.write_bytes(_pack_glb(doc, bin_bytes))
            res = check_gltf.check(p)
        errs = '\n'.join(res['errors'])
        warns = '\n'.join(res['warnings'])
        for expected in (
            'Wrong asset version', 'depends on another buffer', 'Buffer length differs',
            'Unknown extensions', 'used and not declared', 'two parents', 'unit quaternion',
            'sits in a loop', 'scene root has a parent', '2 skins', 'Bad inverse bind matrices',
            'primitives differ in face shapes', 'face shapes without names', 'attribute lengths differ',
            'no bounds', 'normals are not unit', 'tangents are not unit', 'handedness',
            'restart value', 'repeat a corner', 'weights do not add up', 'negative weights',
            'joint out of range', 'more than four influences', 'missing UV set', 'vertex colour',
            'shape 0 POSITION', 'no normals', 'no tangents', 'not skinned', 'no material',
            'not bound to the skin', 'points nowhere', 'bad alpha mode', 'cutoff without mask',
            'not embedded', 'not a PNG',
        ):
            self.assertIn(expected, errs)
        for w_expected in ('declared and not used', 'tangents lean', 'unused vertices', 'zero weight', 'Unused textures'):
            self.assertIn(w_expected, warns)


# =============================================================================
# 5. check_khronos.py
# =============================================================================

class TestCheckKhronos(unittest.TestCase):
    def test_package_discovery_and_missing(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            mod_dir = base / 'val'
            mod_dir.mkdir()
            entry = mod_dir / 'module.mjs'
            entry.write_text('export const version = () => "2.0";\n', encoding='utf-8')

            with mock.patch.dict(os.environ, {'MURIM_GLTF_VALIDATOR': str(mod_dir)}, clear=False):
                self.assertEqual(check_khronos.package(), entry)

            # Discover via LOCALAPPDATA npm cache
            npx_dir = base / 'local' / 'npm-cache' / '_npx' / 'abc' / 'node_modules' / 'gltf-validator'
            npx_dir.mkdir(parents=True)
            npx_entry = npx_dir / 'module.mjs'
            npx_entry.write_text('', encoding='utf-8')
            env = {k: v for k, v in os.environ.items() if k != 'MURIM_GLTF_VALIDATOR'}
            env['LOCALAPPDATA'] = str(base / 'local')
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(Path, 'home', return_value=base / 'empty_home'),
                mock.patch.object(check_khronos.shutil, 'which', return_value=None),
            ):
                self.assertEqual(check_khronos.package(), npx_entry)

            # Discover via npm root -g
            glob_dir = base / 'npm_global' / 'gltf-validator'
            glob_dir.mkdir(parents=True)
            glob_entry = glob_dir / 'module.mjs'
            glob_entry.write_text('', encoding='utf-8')
            env['LOCALAPPDATA'] = str(base / 'empty_local')
            fake_npm = SimpleNamespace(stdout=str(base / 'npm_global') + '\n')
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(Path, 'home', return_value=base / 'empty_home'),
                mock.patch.object(check_khronos.shutil, 'which', return_value='npm'),
                mock.patch.object(check_khronos.subprocess, 'run', return_value=fake_npm),
            ):
                self.assertEqual(check_khronos.package(), glob_entry)

            # Missing everywhere -> SystemExit
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(Path, 'home', return_value=base / 'empty_home'),
                mock.patch.object(check_khronos.shutil, 'which', return_value=None),
            ):
                with self.assertRaises(SystemExit) as cm:
                    check_khronos.package()
                self.assertIn('gltf-validator was not found', str(cm.exception))

    def test_main_clean_warn_error_and_empty(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            stage, art = base / 'stage', base / 'art'
            (stage / 'GLB').mkdir(parents=True)

            # Empty GLB folder
            with mock.patch.object(sys, 'argv', ['check_khronos.py', '--art', str(art), '--stage', str(stage)]):
                with self.assertRaises(SystemExit) as cm:
                    check_khronos.main()
            self.assertIn('No GLB', str(cm.exception))

            glb = stage / 'GLB' / 'SK_SJ2_02_Pilot.glb'
            glb.write_bytes(b'glTF')
            mod_dir = base / 'val'
            mod_dir.mkdir()
            (mod_dir / 'module.mjs').write_text('', encoding='utf-8')

            # Node error -> SystemExit with stderr
            fail_proc = SimpleNamespace(returncode=1, stdout='', stderr='node crashed')
            with (
                mock.patch.dict(os.environ, {'MURIM_GLTF_VALIDATOR': str(mod_dir)}),
                mock.patch.object(sys, 'argv', ['check_khronos.py', '--art', str(art), '--stage', str(stage)]),
                mock.patch.object(check_khronos.subprocess, 'run', return_value=fail_proc),
            ):
                with self.assertRaises(SystemExit) as cm:
                    check_khronos.main()
            self.assertIn('node crashed', str(cm.exception))

            # Clean pass -> writes khronos.json, exit False
            clean_payload = {
                'validator': 'Khronos glTF Validator',
                'version': '2.0.0',
                'files': [{'file': glb.name, 'sha256': '00', 'errors': 0, 'warnings': 0, 'info': 0, 'issues': []}],
            }
            ok_proc = SimpleNamespace(returncode=0, stdout=json.dumps(clean_payload), stderr='')
            out_buf = io.StringIO()
            with (
                mock.patch.dict(os.environ, {'MURIM_GLTF_VALIDATOR': str(mod_dir)}),
                mock.patch.object(sys, 'argv', ['check_khronos.py', '--art', str(art), '--stage', str(stage)]),
                mock.patch.object(check_khronos.subprocess, 'run', return_value=ok_proc),
                contextlib.redirect_stdout(out_buf),
            ):
                with self.assertRaises(SystemExit) as cm:
                    runpy.run_path(str(R2_DIR / 'check_khronos.py'), run_name='__main__')
            self.assertEqual(cm.exception.code, False)
            saved = json.loads((art / 'khronos.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['files'][0]['errors'], 0)

            # Errors/warnings -> exit True
            bad_payload = dict(clean_payload, files=[{
                'file': glb.name, 'sha256': '00', 'errors': 1, 'warnings': 2, 'info': 0, 'issues': ['BAD_ACCESSOR'],
            }])
            bad_proc = SimpleNamespace(returncode=0, stdout=json.dumps(bad_payload), stderr='')
            out_buf = io.StringIO()
            with (
                mock.patch.dict(os.environ, {'MURIM_GLTF_VALIDATOR': str(mod_dir)}),
                mock.patch.object(sys, 'argv', ['check_khronos.py', '--art', str(art), '--stage', str(stage)]),
                mock.patch.object(check_khronos.subprocess, 'run', return_value=bad_proc),
                contextlib.redirect_stdout(out_buf),
            ):
                with self.assertRaises(SystemExit) as cm:
                    check_khronos.main()
            self.assertEqual(cm.exception.code, True)
            self.assertIn('BAD_ACCESSOR', out_buf.getvalue())


# =============================================================================
# 6. check_record.py
# =============================================================================

class TestCheckRecord(unittest.TestCase):
    GLB, POSES = 'a' * 64, 'b' * 64       # hashes of the measured GLB and of its posed points

    def _make_check_report(self, asset_name: str, *, passed: bool, full: bool = True) -> dict:
        poses = {
            name: {
                'stretched_percent': 0.15,
                'stretched_with_equipment_percent': 0.18,
                'abrupt_seam_mm': 12.5,
                'through_percent': 0.4,
                'folded_percent': 0.25,
            }
            for name in ('stance', 'walk', *(f'step_{k}' for k in range(1, 7)),
                         'stride_l', 'stride_r', 'reach', 'elbow', 'crouch', 'twist', 'overhead')
        }
        if not full:
            return {
                'asset': asset_name,
                'passed': passed,
                'made_with': {},
                'limits': {},
                'native': {'poses': {}, 'open_edges': {}},
                'levels': {},
                'clip_files': {},
                'glb': {'parts': {}},
                'fbx': {'parts': {}},
                'faults': ['synthetic failure'],
            }
        clips = ('Idle', 'Walk', 'Raise')
        measured = [f'rig/{asset_name}.blend', f'GLB/{asset_name}.glb',
                    *(f'{folder}/{asset_name}.fbx' for folder in ('FBX', 'LOD1', 'LOD2')),
                    *(f'Clips/A_{asset_name}_{clip}.fbx' for clip in clips)]
        return {
            'asset': asset_name,
            'passed': passed,
            'sha256': dict.fromkeys(measured, self.GLB),
            'made_with': {'built_with': 'Blender 5.2', 'role': 'render station'},
            'limits': {'LOD1 outline, mm': {'limit': 3.0}, 'LOD2 outline, mm': {'limit': 7.2}},
            'native': {
                'seen_sha256': self.POSES,
                'poses': poses,
                'layers_without': ['collar'],
                'opposite_leg': 0.005,
                'sole_error_mm': [0.02, 0.04],
                'height': {'error_mm': 1.5, 'reason': 'hair knot'},
                'open_body_edge': {'in_view_mm': 4.0, 'without': 'sleeve', 'from_any_direction_mm': 8.5},
                'open_body_edge_walk': {'step_1': {'in_view_mm': 5.2}},
                'hands': {
                    'l': {'gap_mm': {'thumb': 0.2, 'index': 0.3, 'middle': 0.4, 'ring': 0.5, 'pinky': 0.6},
                          'grip': 'rests', 'inside_clothing_mm': 1.1, 'deepest_mm': 4.0},
                    'r': {'gap_mm': {'thumb': 0.1, 'index': 0.2, 'middle': 0.25, 'ring': 0.3, 'pinky': 0.35},
                          'deepest_mm': 0.9},
                },
                'arms': {
                    side: {
                        'elbow': {'mm': 2.0}, 'forearm': {'mm': 1.5}, 'hand': {'mm': 0.5},
                        'walk_mm': {'step_1': 3.5}, 'gear_mm_with_walk': -1.2,
                    }
                    for side in 'lr'
                },
                'gear': {
                    'comes_apart': {'mm': 1.2},
                    'cords': [{'walk_mm': 1.5, 'test_mm': 2.0}],
                    'groups_without_hold': [],
                    'in_the_air': [],
                },
                'fold_border': 0,
                'loose_parts': [{'fault': False, 'mm': 0.5}],
                'clips': {clip: {'lowest_foot_mm': -0.5, 'most_stretched_percent': 0.12} for clip in clips},
                'parts': {'Body': {'triangles': 12000}},
                'retarget': {'check': {'wrist_difference_mm': 1.25}},
                'open_edges': {'Body': {'intended': 'covered by tunic', 'edges': 16, 'mm': 250.0}},
            },
            'levels': {
                'LOD1': {
                    'fold_border': 0, 'body_bounds_change_mm': 0.8, 'outline_mm': 1.9,
                    'poses': {'stance': {'stretched_percent': 0.1}},
                    'eyes_open_percent': 2.5, 'eyeballs_mm2': {'level': {'blink': [0.2, 0.3]}}, 'triangles': 5400,
                },
                'LOD2': {
                    'fold_border': 0, 'body_bounds_change_mm': 1.2, 'outline_mm': 4.1,
                    'poses': {'stance': {'stretched_percent': 0.2}},
                    'eyes_open_percent': 3.5, 'triangles': 1800,
                },
            },
            'clip_files': {clip: {'joint_error_mm': 0.3, 'face_curve_error': 0.002} for clip in clips},
            'glb': {'parts': {'Body': {'bounds_error_mm': 0.05}}},
            'gltf': {'joints': 89},
            'fbx': {'parts': {'Body': {'bounds_error_mm': 0.06, 'turned_normals': {'area_percent': 0.05, 'spot_cm2': 0.01}}}},
            'faults': [],
        }

    def _hair(self, asset_name: str, **changes) -> dict:
        return {'asset': asset_name, 'sha256': self.GLB, 'floating_roots': 0, 'sunk_roots': 0, 'max_floating_mm': 0.3, 'max_sunk_mm': 0.7,
                'reversed_normals': 0, 'warnings': {}, 'max_influences': 4, **changes}

    def _seen(self, asset_name: str, whole: int, beside_slit: int, **changes) -> dict:
        """A visibility report with a declared slit of 40 mm2 in the walk and one of 20 mm2 in the stride."""
        return {
            'asset': asset_name,
            'seen_sha256': self.POSES,
            'passed': True,
            'stance_walk': {'mm2': whole, 'counts_mm2': beside_slit, 'pose': 'walk', 'view_degrees': 45,
                            'piece': 'leg', 'through': 'robe', 'at': [0.1, 0.2, 0.3]},
            'strides': {'mm2': 40, 'pose': 'stride_l', 'view_degrees': 90,
                        'piece': 'calf', 'through': 'hem', 'at': [0.0, 0.1, 0.4]},
            'declared': [
                {'mm2': 40, 'limit_mm2': 50, 'over_its_limit': False, 'pose': 'walk', 'view_degrees': 45, 'why': 'slit'},
                {'mm2': 20, 'limit_mm2': 40, 'over_its_limit': False, 'pose': 'stride_l', 'view_degrees': 90, 'why': 'vent'},
            ],
            **changes,
        }

    def test_generates_checks_markdown_with_all_optional_reports(self):
        """02 meets every limit. 03 fails its checks. 04 shows too much leg, which a declared slit does not excuse. 05 lacks evidence."""
        pilot, shipwright, runner, factor = names = (
            'SK_SJ2_02_Pilot', 'SK_SJ2_03_Shipwright', 'SK_SJ2_04_Runner', 'SK_SJ2_05_TeaFactor')
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            art, here = base / 'art', base / 'here'
            (art / 'checks').mkdir(parents=True)
            here.mkdir()
            for name in names:
                (art / 'checks' / f'{name}.json').write_text(
                    json.dumps(self._make_check_report(name, passed=name != shipwright, full=name != shipwright)),
                    encoding='utf-8',
                )
            (art / 'khronos.json').write_text(json.dumps({
                'files': [{'file': f'{name}.glb', 'sha256': self.GLB, 'errors': int(name == shipwright), 'warnings': 2 * (name == shipwright)}
                          for name in names],
            }), encoding='utf-8')
            (art / 'head.json').write_text(json.dumps({
                'residents': [{'asset': name, 'sha256': self.GLB, 'faults': ['jaw moved'] if name == shipwright else []} for name in names],
            }), encoding='utf-8')
            (art / 'hair.json').write_text(json.dumps({
                'residents': [              # none for 05
                    self._hair(pilot),
                    self._hair(shipwright, floating_roots=2, max_floating_mm=1.4, reversed_normals=1, warnings={'fold': 1}),
                    self._hair(runner),
                ],
            }), encoding='utf-8')
            (art / 'seen.json').write_text(json.dumps({
                'residents': [
                    self._seen(pilot, 290, 250),
                    {'asset': shipwright, 'stance_walk': {'mm2': 0}, 'strides': {'mm2': 0}, 'passed': True},
                    self._seen(runner, 350, 310),
                    self._seen(factor, 290, 250, seen_sha256='c' * 64),     # of other poses
                ],
            }), encoding='utf-8')
            (here / 'notes.json').write_text(json.dumps({'02': ['Verified hem slit']}), encoding='utf-8')

            out_buf = io.StringIO()
            with mock.patch.object(sys, 'argv', ['check_record.py', str(art), str(here)]), contextlib.redirect_stdout(out_buf):
                runpy.run_path(str(R2_DIR / 'check_record.py'), run_name='__main__')
            md = (here / 'CHECKS.md').read_text(encoding='utf-8')
            self.assertIn('**PASS**', md)
            self.assertIn('**FAIL**', md)
            self.assertIn('| **Result** | | **PASS** | **FAIL** | **FAIL** | **INCOMPLETE** |', md)
            self.assertIn('Without it 310', md)
            self.assertIn('declared 20 of 40', md)
            self.assertIn('covered by tunic', md)
            self.assertIn('- Verified hem slit', md)
            self.assertIn('0 / 0', md)
            self.assertIn('1 / 2', md)
            # What each person is told: no reason at all for 02, and exactly the ones that hold for the others.
            told = dict(part.split('**', 1) for part in md.split('## Faults and notes')[1].split('\n**')[1:])
            told = {i: [line for line in text.splitlines() if line] for i, text in told.items()}
            self.assertEqual(told['02'], ['- Verified hem slit'])
            self.assertEqual(told['03'][:2], ['- synthetic failure', '- native or exported model'])
            self.assertIn('- animation clips', told['03'])
            self.assertEqual(told['04'], ['- cloth visibility'])
            self.assertEqual(told['05'], ['- hair for this GLB', '- cloth visibility for these poses'])
            visible = next(line for line in md.splitlines() if line.startswith('| Leg or skin seen through cloth, stance and walk'))
            _, _, _, first, _, third, *_ = visible.split('|')
            self.assertNotIn('**FAIL**', first)
            self.assertIn('350 **FAIL**', third)

            # Second run with only 1 arg and no optional reports exercises else-{} fallbacks
            art_min = base / 'art_min'
            (art_min / 'checks').mkdir(parents=True)
            (art_min / 'checks' / 'SK_SJ2_02_Pilot.json').write_text(
                json.dumps(self._make_check_report('SK_SJ2_02_Pilot', passed=True, full=False)),
                encoding='utf-8',
            )
            with mock.patch.object(sys, 'argv', ['check_record.py', str(art_min)]), contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(R2_DIR / 'check_record.py'), run_name='__main__')
            self.assertTrue((art_min / 'CHECKS.md').is_file())
            self.assertIn('| **Result** | | **FAIL** |', (art_min / 'CHECKS.md').read_text(encoding='utf-8'))      # its own check names a fault


# =============================================================================
# 7. slot.py
# =============================================================================

class TestSlot(unittest.TestCase):
    def test_host_name_and_host_slots(self):
        with mock.patch.dict(os.environ, {'COMPUTERNAME': '  my-box  '}, clear=False):
            self.assertEqual(slot.host_name(), 'MY-BOX')
        env_no_comp = {k: v for k, v in os.environ.items() if k != 'COMPUTERNAME'}
        with mock.patch.dict(os.environ, env_no_comp, clear=True), mock.patch.object(slot.socket, 'gethostname', return_value='fallback-pc'):
            self.assertEqual(slot.host_name(), 'FALLBACK-PC')

        # Env var overrides (valid, invalid, non-positive)
        with mock.patch.dict(os.environ, {'MURIM_DCC_SLOTS': '6', 'TWOM_DCC_MAX_CONCURRENT': '2'}):
            self.assertEqual(slot.host_slots(), 6)
        with mock.patch.dict(os.environ, {'MURIM_DCC_SLOTS': 'bad', 'TWOM_DCC_MAX_CONCURRENT': '2'}):
            self.assertEqual(slot.host_slots(), 2)

        with tempfile.TemporaryDirectory() as td:
            fake_root = Path(td)
            cfg_dir = fake_root / '.agents'
            cfg_dir.mkdir()
            cfg = cfg_dir / 'orchestrator.json'
            base_env = {k: v for k, v in os.environ.items() if k not in ('MURIM_DCC_SLOTS', 'TWOM_DCC_MAX_CONCURRENT')}
            base_env['COMPUTERNAME'] = 'RENDER-NODE'

            cfg.write_text(json.dumps({'workspace': {'toolConcurrency': {'hosts': {'render-node': 5}, 'default': 2}}}), encoding='utf-8')
            with mock.patch.dict(os.environ, base_env, clear=True), mock.patch.object(slot, 'ROOT', fake_root):
                self.assertEqual(slot.host_slots(), 5)

            base_env['COMPUTERNAME'] = 'OTHER-BOX'
            with mock.patch.dict(os.environ, base_env, clear=True), mock.patch.object(slot, 'ROOT', fake_root):
                self.assertEqual(slot.host_slots(), 2)

            # Corrupt orchestrator.json falls back to HOST_SLOTS / DEFAULT_SLOTS
            cfg.write_text('{bad json', encoding='utf-8')
            base_env['COMPUTERNAME'] = 'DESKTOP-R78U3KH'
            with mock.patch.dict(os.environ, base_env, clear=True), mock.patch.object(slot, 'ROOT', fake_root):
                self.assertEqual(slot.host_slots(), 4)
            base_env['COMPUTERNAME'] = 'UNKNOWN-PC'
            with mock.patch.dict(os.environ, base_env, clear=True), mock.patch.object(slot, 'ROOT', fake_root):
                self.assertEqual(slot.host_slots(), slot.DEFAULT_SLOTS)

    def test_processes_held_enter_tickets_and_chosen(self):
        # Real read-only process snapshot includes our own PID
        procs = slot.processes()
        self.assertIn(os.getpid(), procs)

        # Snapshot error path -> raises OSError
        fake_k = mock.MagicMock()
        fake_k.CreateToolhelp32Snapshot.return_value = ctypes.wintypes.HANDLE(-1).value
        with mock.patch.object(slot.ctypes, 'WinDLL', return_value=fake_k), mock.patch.object(slot.ctypes, 'get_last_error', return_value=5):
            with self.assertRaises(OSError):
                slot.processes()

        with tempfile.TemporaryDirectory() as td:
            locks = Path(td) / 'slots'
            queue = locks / 'queue'
            queue.mkdir(parents=True)

            # held(): mock first slot busy, second free
            calls = {'n': 0}
            def fake_locking(_fd, mode, _nbytes):
                if mode == slot.msvcrt.LK_NBLCK:
                    calls['n'] += 1
                    if calls['n'] == 1:
                        raise OSError('locked')
            with mock.patch.object(slot, 'LOCKS', locks), mock.patch.object(slot, 'SLOTS', 2), \
                    mock.patch.object(slot.msvcrt, 'locking', side_effect=fake_locking):
                self.assertEqual(slot.held(), 1)

            # enter(): retries once on OSError then succeeds
            gate_path = locks / 'gate.lock'
            attempts = {'n': 0}
            def gate_lock(_fd, _mode, _nbytes):
                attempts['n'] += 1
                if attempts['n'] == 1:
                    raise OSError('busy')
            with gate_path.open('a+b') as gate, \
                    mock.patch.object(slot.msvcrt, 'locking', side_effect=gate_lock), \
                    mock.patch.object(slot.time, 'sleep') as slp:
                slot.enter(gate)
            slp.assert_called_once_with(0.2)

            # tickets(): ignores malformed, prunes dead pid, keeps alive wait & run
            (queue / 'badname.wait').touch()
            (queue / '1-notpid-aaaa-blender.wait').touch()
            dead = queue / '10-999999-aaaa1111-blender.wait'
            dead.touch()
            alive_w = queue / '20-1001-aaaa1111-blender.wait'
            alive_w.touch()
            alive_r = queue / '15-1002-bbbb2222-unreal.run'
            alive_r.touch()
            with mock.patch.object(slot, 'QUEUE', queue):
                line = slot.tickets({1001: 'python.exe', 1002: 'python.exe'})
            self.assertFalse(dead.exists())
            self.assertEqual(line, [
                ('15-1002-bbbb2222-unreal', 'bbbb2222', 'unreal', True),
                ('20-1001-aaaa1111-blender', 'aaaa1111', 'blender', False),
            ])

        # chosen(): priority (unreal > first > blender), fairness by owner busy count, unreal_busy exclusion
        jobs = [
            ('01-1-ownerA-blender', 'ownerA', 'blender', True),
            ('02-2-ownerA-blender', 'ownerA', 'blender', False),
            ('03-3-ownerB-blender', 'ownerB', 'blender', False),
            ('04-4-ownerA-first', 'ownerA', 'first', False),
            ('05-5-ownerB-unreal', 'ownerB', 'unreal', False),
        ]
        # unreal_busy=False -> unreal wins first, then first, then ownerB (less busy than ownerA)
        self.assertEqual(slot.chosen(jobs, free=3, unreal_busy=False), [
            '05-5-ownerB-unreal', '04-4-ownerA-first', '03-3-ownerB-blender',
        ])
        # Only waiting unreal job while unreal_busy=True -> breaks with []
        only_unreal = [('10-1-a-unreal', 'a', 'unreal', False)]
        self.assertEqual(slot.chosen(only_unreal, free=2, unreal_busy=True), [])

    def test_acquire_run_and_main(self):
        with tempfile.TemporaryDirectory() as td:
            locks = Path(td) / 'slots'
            queue = locks / 'queue'
            script_file = Path(td) / 'job.py'
            script_file.write_text('pass\n', encoding='utf-8')

            # acquire(): 1st round ALONE host with foreign blender -> waits & logs after >60s;
            # 2nd round slot 0 busy -> acquires slot 1 and renames ticket to .run
            clock = iter([100.0, 165.0, 165.0, 166.0, 166.0])
            proc_rounds = iter([
                {os.getpid(): 'python.exe', 4444: 'blender.exe'},
                {os.getpid(): 'python.exe'},
            ])
            lock_calls = {'slot_attempts': 0}
            real_locking = slot.msvcrt.locking

            def custom_locking(fd, mode, nbytes):
                # Trigger OSError on first non-gate slot attempt in round 2 so it falls through to 1.lock
                if mode == slot.msvcrt.LK_NBLCK:
                    lock_calls['slot_attempts'] += 1
                    if lock_calls['slot_attempts'] == 3:
                        raise OSError('slot 0 taken')
                return real_locking(fd, mode, nbytes)

            out_buf = io.StringIO()
            with (
                mock.patch.object(slot, 'LOCKS', locks),
                mock.patch.object(slot, 'QUEUE', queue),
                mock.patch.object(slot, 'SLOTS', 2),
                mock.patch.object(slot, 'OWN', 2),
                mock.patch.object(slot, 'host_name', return_value='DESKTOP-17M6601'),
                mock.patch.object(slot, 'processes', side_effect=lambda: next(proc_rounds)),
                mock.patch.object(slot, 'held', return_value=0),
                mock.patch.object(slot.time, 'time', side_effect=lambda: next(clock)),
                mock.patch.object(slot.time, 'sleep') as slp,
                mock.patch.object(slot.msvcrt, 'locking', side_effect=custom_locking),
                contextlib.redirect_stdout(out_buf),
            ):
                lock_fh, run_ticket = slot.acquire('blender')
            try:
                self.assertEqual(run_ticket.suffix, '.run')
                self.assertTrue(run_ticket.is_file())
                self.assertIn('Waiting for a slot', out_buf.getvalue())
                slp.assert_called_once_with(1.5)
            finally:
                run_ticket.unlink(missing_ok=True)
                lock_fh.close()

            # run(): success, AssignProcessToJobObject warning, CreateJobObject failure, SetInformation failure
            fake_k = mock.MagicMock()
            fake_k.CreateJobObjectW.return_value = 111
            fake_k.SetInformationJobObject.return_value = 1
            fake_k.AssignProcessToJobObject.return_value = 1
            fake_proc = SimpleNamespace(_handle=222, wait=lambda: 0)
            with mock.patch.object(slot.ctypes, 'WinDLL', return_value=fake_k), \
                    mock.patch.object(slot.subprocess, 'Popen', return_value=fake_proc) as popen:
                self.assertEqual(slot.run(['cmd', '/c', 'echo']), 0)
            # Below normal priority, no console and no window. The job reads nothing and writes where this process writes.
            popen.assert_called_once()
            self.assertEqual(popen.call_args.args, (['cmd', '/c', 'echo'],))
            asked = dict(popen.call_args.kwargs)
            self.assertEqual(asked.pop('creationflags'), slot.subprocess.BELOW_NORMAL_PRIORITY_CLASS | slot.subprocess.CREATE_NO_WINDOW)
            window = asked.pop('startupinfo')
            self.assertIsInstance(window, slot.subprocess.STARTUPINFO)
            self.assertEqual(window.dwFlags, slot.subprocess.STARTF_USESHOWWINDOW)
            self.assertEqual(window.wShowWindow, slot.subprocess.SW_HIDE)
            self.assertEqual(asked, {'stdin': slot.subprocess.DEVNULL, 'stdout': sys.stdout, 'stderr': sys.stderr})
            fake_k.CloseHandle.assert_called_with(111)

            fake_k.AssignProcessToJobObject.return_value = 0
            warn_buf = io.StringIO()
            with mock.patch.object(slot.ctypes, 'WinDLL', return_value=fake_k), \
                    mock.patch.object(slot.subprocess, 'Popen', return_value=SimpleNamespace(_handle=222, wait=lambda: 7)), \
                    contextlib.redirect_stdout(warn_buf):
                self.assertEqual(slot.run(['cmd']), 7)
            self.assertIn('will not stop with this process', warn_buf.getvalue())

            fake_k.SetInformationJobObject.return_value = 0
            with mock.patch.object(slot.ctypes, 'WinDLL', return_value=fake_k), \
                    mock.patch.object(slot.ctypes, 'get_last_error', return_value=5):
                with self.assertRaises(OSError):
                    slot.run(['cmd'])

            fake_k.CreateJobObjectW.return_value = 0
            with mock.patch.object(slot.ctypes, 'WinDLL', return_value=fake_k), \
                    mock.patch.object(slot.ctypes, 'get_last_error', return_value=5):
                with self.assertRaises(OSError):
                    slot.run(['cmd'])

            # main(): CLI validation, blender (direct + relative + MURIM_FIRST), unreal, gaea (unconfigured & configured), unknown
            with mock.patch.object(sys, 'argv', ['slot.py']):
                with self.assertRaises(SystemExit):
                    slot.main()
            with mock.patch.object(sys, 'argv', ['slot.py', 'unknown']):
                with self.assertRaises(SystemExit):
                    slot.main()
            with mock.patch.object(sys, 'argv', ['slot.py', 'gaea', 'arg']), mock.patch.object(slot, 'GAEA', ''):
                with self.assertRaises(SystemExit) as cm:
                    slot.main()
                self.assertIn('GAEA_SWARM', str(cm.exception))

            def fake_acquire(_kind='blender'):
                tk = Path(td) / 'tk.run'
                tk.touch()
                fh = (Path(td) / 'dummy.lock').open('a+b')
                return fh, tk

            # blender with relative script name & '--' & MURIM_FIRST=1
            with (
                mock.patch.object(sys, 'argv', ['slot.py', 'blender', 'build.py', '--', '--ids', '2']),
                mock.patch.dict(os.environ, {'MURIM_FIRST': '1'}),
                mock.patch.object(slot, 'acquire', side_effect=fake_acquire) as acq,
                mock.patch.object(slot, 'run', return_value=0) as runner,
            ):
                self.assertEqual(slot.main(), 0)
            acq.assert_called_once_with('first')
            self.assertIn('--python', runner.call_args[0][0])
            self.assertFalse((Path(td) / 'tk.run').exists())

            # blender with explicit file path, unreal, and configured gaea
            for argv, expected_kind in (
                (['slot.py', 'blender', str(script_file), '--flag'], 'blender'),
                (['slot.py', 'unreal', 'Proj.uproject', '-run=Test'], 'unreal'),
                (['slot.py', 'gaea', 'terrain.tor'], 'gaea'),
            ):
                with (
                    mock.patch.object(sys, 'argv', argv),
                    mock.patch.dict(os.environ, {'MURIM_FIRST': '0'}),
                    mock.patch.object(slot, 'GAEA', 'Gaea.Swarm.exe'),
                    mock.patch.object(slot, 'acquire', side_effect=fake_acquire) as acq,
                    mock.patch.object(slot, 'run', return_value=0),
                ):
                    self.assertEqual(slot.main(), 0)
                acq.assert_called_once_with(expected_kind)


# =============================================================================
# 8. check_hair.py
# =============================================================================

class TestCheckHair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skin_v, cls.skin_tri = _make_sphere_skin()
        cls.skin = cls.skin_v[cls.skin_tri]

    def test_unit_helpers_grid_weld_read_and_warnings(self):
        # lane_of & ends
        c_xyz, c_uv, c_nrm, c_tri = _make_hair_card('lock', 6)
        lane = check_hair.lane_of(c_uv)
        self.assertIsNotNone(lane)
        self.assertEqual(lane[0], 'lock')
        self.assertIsNone(check_hair.lane_of(np.array([[0.01, 0.01], [0.95, 0.95]])))
        self.assertEqual(check_hair.ends(c_uv, [[0, 1], [10, 11]], None), 0)

        # grid(): valid, single-row None, and triangle spanning 2 rows None
        rows = check_hair.grid(c_uv, c_tri)
        self.assertEqual(len(rows), 6)
        self.assertIsNone(check_hair.grid(c_uv[:2], np.array([[0, 1, 0]])))
        bad_tri = c_tri.copy()
        bad_tri[0] = [0, 1, 5]  # row 0 to row 2 -> ptp == 2
        self.assertIsNone(check_hair.grid(c_uv, bad_tri))

        # weld(): merges close-UV duplicate vertices and preserves split-UV vertices
        w_xyz = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
        w_uv = np.array([[0.1, 0.1], [0.1001, 0.1], [0.5, 0.5], [0.2, 0.2]])
        keep, nums = check_hair.weld(w_xyz, w_uv)
        self.assertEqual(len(keep), 3)
        self.assertEqual(nums[0], nums[1])
        self.assertNotEqual(nums[0], nums[2])

        # measure() covering clean, floating-root, scalp-gap, clipping, buried, stretched, fold, collapsed-uv, lane, reversed UV, unreadable
        clean_c = _make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=0.0)
        float_c = _make_hair_card('lock', 7, (6.0, 8.0, 2.0), across=0.5)
        gap_c = _make_hair_card('lock', 7, (-.3, 16.0, -.2), across=1.0)
        clip_c = _make_hair_card('lock', 7, (0.5, -14.0, -15.0), across=1.5)
        buried_c = _make_hair_card('lock', 7, (-2.0, -3.0, -2.5), across=2.0)
        rev_uv_c = _make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=2.5, reverse_uv=True)
        fold_c = _make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=3.0, flip_winding=True)
        col_uv_c = _make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=3.5, collapse_uv=True)
        bad_lane_c = _make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=4.0, outside_lane=True)
        # Stretched step (> 20 mm and > 2.5 * median)
        st_xyz, st_uv, st_nrm, st_tri = _make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=4.5)
        st_xyz[6:] += np.array([0.0, -0.045, 0.0])
        stretch_c = (st_xyz, st_uv, st_nrm, st_tri)
        # Shuffled unreadable with reversed normals
        u_xyz, u_uv, u_nrm, u_tri = _make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=5.0, flip_winding=True)
        perm = np.random.default_rng(7).permutation(len(u_xyz))
        unreadable_c = (u_xyz[perm], u_uv[perm], u_nrm[perm], np.argsort(perm)[u_tri])
        # Soft tip-root-tip card
        soft_c = _make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=5.5, soft_way=True)

        all_cards = [clean_c, float_c, gap_c, clip_c, buried_c, rev_uv_c, fold_c, col_uv_c, bad_lane_c, stretch_c, unreadable_c, soft_c]
        base = np.cumsum([0] + [len(c[0]) for c in all_cards])
        res = check_hair.measure(
            np.vstack([c[0] for c in all_cards]),
            np.vstack([c[1] for c in all_cards]),
            np.vstack([c[2] for c in all_cards]),
            np.vstack([c[3] + off for c, off in zip(all_cards, base)]),
            self.skin,
        )
        self.assertEqual(res[0]['warnings'], [])
        self.assertIn('floating-root', res[1]['warnings'])
        self.assertIn('scalp-gap', res[2]['warnings'])
        self.assertIn('clipping', res[3]['warnings'])
        self.assertIn('buried', res[4]['warnings'])
        self.assertEqual(res[5]['warnings'], [])
        self.assertIn('fold', res[6]['warnings'])
        self.assertIn('collapsed-uv', res[7]['warnings'])
        self.assertIn('lane', res[8]['warnings'])
        self.assertIn('stretched', res[9]['warnings'])
        self.assertEqual(res[10]['warnings'], ['fold', 'unreadable'])
        # Mixed root/tip order in same mesh makes tip-root-tip soft card unreadable;
        # consistent root-first order reads soft card cleanly with zero warnings
        self.assertEqual(res[11]['warnings'], ['unreadable'])
        pair_cards = [clean_c, soft_c]
        pair_base = np.cumsum([0, len(clean_c[0])])
        pair_res = check_hair.measure(
            np.vstack([c[0] for c in pair_cards]),
            np.vstack([c[1] for c in pair_cards]),
            np.vstack([c[2] for c in pair_cards]),
            np.vstack([c[3] + off for c, off in zip(pair_cards, pair_base)]),
            self.skin,
        )
        self.assertEqual(pair_res[1]['warnings'], [])

        # Also test unreadable card with neck != None (sets result['root'] on unreadable branch)
        her_un = check_hair.measure(*unreadable_c, self.skin, neck=1.4)
        self.assertIn('root', her_un[0])
        self.assertIn('unreadable', her_un[0]['warnings'])

        # Far-away card triggers close.any() == False fallback to full skin
        far_xyz = clean_c[0] + np.array([5.0, 0.0, 0.0])
        far_res = check_hair.measure(far_xyz, clean_c[1], clean_c[2], clean_c[3], self.skin)
        self.assertGreater(far_res[0]['root_mm'], 4000.0)

    def test_inspect_chain_row_attempt_clean_and_main(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / 'GLB'
            folder.mkdir()
            out_json = Path(td) / 'hair.json'

            # Clean resident GLB
            res_glb = folder / 'SK_SJ2_02_Pilot.glb'
            _write_hair_glb(res_glb, self.skin_v, self.skin_tri, [_make_hair_card('lock', 7, (-.3, 1.5, 2.0), across=0.0)])

            # Hua Yan GLB: root on skin (step=0), strand on root (step=1), floating strand (step=None)
            lock = _make_hair_card('lock', 7, (-.3, 10.0, 18.0), across=1.0, start=0.8, length=0.05)
            strand = _make_hair_card('lock', 7, (10.0, 22.0), across=1.0, start=1.05, length=0.04)
            air = _make_hair_card('lock', 7, (25.0, 35.0), across=3.0, start=0.9, length=0.04)
            her_glb = folder / 'SK_SJ2_25_HuaYan.glb'
            _write_hair_glb(
                her_glb, self.skin_v, self.skin_tri, [lock, strand, air],
                body_mesh_name='SK_SJ2_25_HuaYan_Body', body_mat_name='M_SJ_HuaYan_Body',
                hair_mat_name='M_SJ2_HuaYan_Hair', neck_y=1.45,
            )

            # Error GLBs: missing body, missing hair, 5 influences
            no_body = Path(td) / 'SK_SJ2_03_Shipwright.glb'
            _write_hair_glb(no_body, self.skin_v, self.skin_tri, [lock], include_body=False)
            with self.assertRaisesRegex(ValueError, 'no Body mesh'):
                check_hair.inspect(no_body)

            no_hair = Path(td) / 'SK_SJ2_04_Runner.glb'
            _write_hair_glb(no_hair, self.skin_v, self.skin_tri, [], include_hair=False)
            with self.assertRaisesRegex(ValueError, 'no cards'):
                check_hair.inspect(no_hair)

            five_inf = Path(td) / 'SK_SJ2_05_TeaFactor.glb'
            _write_hair_glb(five_inf, self.skin_v, self.skin_tri, [lock], five_influences=True)
            err_msg, err_cards = check_hair.attempt(five_inf)
            self.assertIn('more than four influences', err_msg)
            self.assertEqual(err_cards, [])

            # Inspect Hua Yan row
            her_row, her_cards = check_hair.row(her_glb)
            self.assertEqual(her_row['start_on_cards'], 1)
            self.assertEqual(her_row['longest_chain'], 1)
            self.assertEqual(her_row['floating_roots'], 1)
            self.assertEqual([c['step'] for c in her_cards], [0, 1, None])
            self.assertFalse(check_hair.clean(her_row))

            # CLI main(): empty folder error & missing --ids error
            empty_dir = Path(td) / 'empty'
            empty_dir.mkdir()
            with mock.patch.object(sys, 'argv', ['check_hair.py', '--folder', str(empty_dir), '--out', str(out_json)]):
                with self.assertRaises(SystemExit) as cm:
                    check_hair.main()
            self.assertIn('No SK_SJ2_', str(cm.exception))

            with mock.patch.object(sys, 'argv', ['check_hair.py', '--folder', str(folder), '--out', str(out_json), '--ids', '2', '99']):
                with self.assertRaises(SystemExit) as cm:
                    check_hair.main()
            self.assertIn('Only', str(cm.exception))

            # Run main() on resident + Hua Yan (with --worst 2), then rerun --ids 2 with corrupt 03 to test cache reuse + FAIL
            out_buf = io.StringIO()
            with (
                mock.patch.object(check_hair, 'ProcessPoolExecutor', _SyncPool),
                mock.patch.object(sys, 'argv', ['check_hair.py', '--folder', str(folder), '--out', str(out_json), '--worst', '2']),
                contextlib.redirect_stdout(out_buf),
            ):
                with self.assertRaises(SystemExit) as cm:
                    check_hair.main()
            self.assertEqual(cm.exception.code, True)  # Hua Yan has floating air card
            saved = json.loads(out_json.read_text(encoding='utf-8'))
            self.assertEqual(len(saved['residents']), 2)
            self.assertIn('start on other cards', out_buf.getvalue())

            # Corrupt GLB + cached Hua Yan row preserved when filtering --ids 2 3
            (folder / 'SK_SJ2_03_Shipwright.glb').write_bytes(b'corrupt')
            out_buf2 = io.StringIO()
            with (
                mock.patch.object(check_hair, 'ProcessPoolExecutor', _SyncPool),
                mock.patch.object(sys, 'argv', ['check_hair.py', '--folder', str(folder), '--out', str(out_json), '--ids', '2', '3']),
                contextlib.redirect_stdout(out_buf2),
            ):
                with self.assertRaises(SystemExit) as cm:
                    check_hair.main()
            self.assertEqual(cm.exception.code, True)
            self.assertIn('FAIL  SK_SJ2_03_Shipwright', out_buf2.getvalue())
            saved2 = json.loads(out_json.read_text(encoding='utf-8'))
            # Resident 02 + cached Hua Yan 25 stay in hair.json
            self.assertEqual({r['asset'] for r in saved2['residents']}, {'SK_SJ2_02_Pilot', 'SK_SJ2_25_HuaYan'})


# =============================================================================
# 9. check_head.py
# =============================================================================

class TestCheckHead(unittest.TestCase):
    def test_place_regions_declared_distance_hidden_holes_and_solid(self):
        # Cover every branch of place(i, q) and eyes_and_mouth (resident + Hua Yan)
        top, low, mid = check_head.eyes_and_mouth(2)
        h_top, h_low, _ = check_head.eyes_and_mouth(25)
        self.assertGreater(h_low, h_top)
        size = low - top
        pt = lambda side, down, back: np.array([mid + side * size, top + down * size, back * size])
        expected = [
            ((0.0, -1.7, 0.2), 'crown or headwear'),
            ((0.0, -1.1, 1.5), 'crown or headwear'),
            ((0.0, -1.2, 2.5), 'back of the crown'),
            ((0.0, 0.8, 2.5), 'nape'),
            ((0.0, 0.1, 2.5), 'back of the head'),
            ((0.0, 2.1, 0.5), 'throat'),
            ((0.2, -0.5, 0.2), 'forehead'),
            ((0.9, -0.5, 0.2), 'left temple'),
            ((-0.9, -0.5, 0.2), 'right temple'),
            ((1.0, -0.1, 1.2), 'left temple'),
            ((1.0, 0.4, 1.2), 'left ear'),
            ((1.0, 1.0, 1.2), 'left jaw'),
            ((0.1, 0.1, 0.2), 'bridge of the nose'),
            ((0.5, 0.1, 0.2), 'left eye'),
            ((-0.5, 0.1, 0.2), 'right eye'),
            ((0.1, 0.5, 0.2), 'nose'),
            ((0.6, 0.5, 0.2), 'left cheek'),
            ((0.2, 1.0, 0.2), 'mouth'),
            ((0.65, 1.0, 0.2), 'left cheek'),
            ((0.9, 1.0, 0.2), 'left jaw'),
            ((0.2, 1.5, 0.2), 'chin'),
            ((-0.7, 1.5, 0.2), 'right jaw'),
        ]
        for coords, label in expected:
            self.assertEqual(check_head.place(2, pt(*coords)), label)

        # declared(): list format (relative + floor z > 500), legacy dict format, duplicate names, missing fields
        p2 = core.person(2)
        nose = np.array([0.0, -0.1, 1.5])
        decl_list = [
            {'area': 'skin', 'why': 'scar', 'limit_mm': 4, 'centre': [0, 0, 10], 'radius_mm': 15},
            {'area': 'skin', 'why': 'second', 'limit_mm': 5, 'centre': [0, 0, 1510], 'radius_mm': 15},
            {'area': 'skin', 'why': 'third', 'limit_mm': 6, 'centre': [0, 0, 1520], 'radius_mm': 15},
        ]
        with mock.patch.object(core, 'settings', return_value=decl_list):
            parsed = check_head.declared(p2, nose)
        self.assertEqual([r['name'] for r in parsed], ['skin, declared', 'skin, declared 2', 'skin, declared 3'])
        self.assertAlmostEqual(parsed[1]['take'][0]['ball'][2], 10.0, places=3)

        legacy = {'changed': [{'name': 'brow', 'reason': 'fix', 'limit': 7, 'take': [{'ball': [0, 0, 0, 10]}]}]}
        with mock.patch.object(core, 'settings', return_value=legacy):
            self.assertEqual(check_head.declared(p2, nose)[0]['name'], 'brow')

        with mock.patch.object(core, 'settings', return_value=[{'area': 'bad'}]):
            with self.assertRaises(ValueError):
                check_head.declared(p2, nose)

        # distance() empty & far away; hidden(); open_rims() closed vs open; holes(); solid()
        tri_far = _make_box_tris(np.array([10.0, 0.0, 0.0]), np.array([0.1, 0.1, 0.1]))
        self.assertEqual(len(check_head.distance(np.zeros((0, 3)), tri_far)), 0)
        np.testing.assert_array_equal(check_head.distance(np.zeros((2, 3)), tri_far), [999.0, 999.0])

        blocker = np.array([[[-1.0, -1.0, 1.0], [1.0, -1.0, 1.0], [0.0, 1.0, 1.0]]], dtype='d')
        pts_h = np.array([[0.0, 0.0, 0.5], [5.0, 5.0, 0.5]], dtype='d')
        np.testing.assert_array_equal(check_head.hidden(pts_h, blocker, np.array([0.0, 0.0, 0.0])), [True, False])

        # Closed box has no open rims
        box_v = np.array([
            [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
            [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1],
        ], dtype='d')
        box_t = np.array([
            [0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7],
            [0, 1, 5], [0, 5, 4], [2, 3, 7], [2, 7, 6],
            [0, 4, 7], [0, 7, 3], [1, 2, 6], [1, 6, 5],
        ], dtype='i8')
        self.assertEqual(check_head.open_rims(box_t), [])
        # Open quad with meant rim count removed vs extra hole kept
        n_ring = face_eyes.COUNT
        ang = np.linspace(0.0, 2.0 * np.pi, n_ring, endpoint=False)
        outer = np.stack((np.cos(ang), np.sin(ang), np.zeros(n_ring)), axis=-1)
        inner = outer * 0.5
        ring_v = np.vstack((outer, inner))
        i0 = np.arange(n_ring)
        i1 = (i0 + 1) % n_ring
        ring_t = np.vstack((np.stack((i0, i1, n_ring + i1), axis=1), np.stack((i0, n_ring + i1, n_ring + i0), axis=1)))
        # Inner rim (size COUNT) is near, outer rim (size COUNT) is also near -> both matched by meant=[COUNT, COUNT, mouth]
        near_all = np.ones(len(ring_v), bool)
        self.assertEqual(check_head.holes(p2, SimpleNamespace(tri=ring_t), near_all), [])
        # For Hua Yan (meant=[]), both rims are reported as holes; if near is False, ignored
        self.assertEqual(len(check_head.holes(audit_r2.HERO, SimpleNamespace(tri=ring_t), near_all)), 2)
        self.assertEqual(check_head.holes(audit_r2.HERO, SimpleNamespace(tri=ring_t), np.zeros(len(ring_v), bool)), [])

        # solid() drops zero-area degenerate triangles
        deg_v = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype='d')
        deg_t = np.array([[0, 1, 2], [0, 0, 1]], dtype='i8')
        np.testing.assert_array_equal(check_head.solid(deg_v, deg_t), [True, False])

    def test_read_groomed_compare_summary_attempt_and_main(self):
        p2 = core.person(2)
        hero = audit_r2.HERO
        nose = np.array([0.0, -0.10, 1.50])
        old_body = _make_synth_head_body(p2, nose=nose)

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            old_glb = base / 'old_02.glb'
            new_glb = base / 'GLB' / 'SK_SJ2_02_Pilot.glb'
            new_glb.parent.mkdir()
            _write_head_glb(old_glb, old_body, p2.key)
            _write_head_glb(new_glb, old_body, p2.key)

            # read() roundtrip (named _Body and unnamed Hua Yan mesh) and error case
            loaded = check_head.read(old_glb, p2.key)
            self.assertIn('Eyes', loaded.rest)
            self.assertIn('Garments', loaded.rest)
            np.testing.assert_allclose(loaded.joint, old_body.joint, atol=1e-5)

            hero_body = _make_synth_head_body(hero, nose=nose, face_slot=False, with_eyes=False)
            hero_glb = base / 'GLB' / 'SK_SJ2_25_HuaYan.glb'
            _write_head_glb(hero_glb, hero_body, hero.key, named_body=False, body_mat_prefix='M_SJ', body_suffix='_Body')
            loaded_hero = check_head.read(hero_glb, hero.key)
            self.assertEqual(len(loaded_hero.v), len(hero_body.v))

            bad_body_glb = base / 'nobody.glb'
            _write_head_glb(bad_body_glb, old_body, 'WrongKey')
            with self.assertRaisesRegex(ValueError, 'no body mesh'):
                check_head.read(bad_body_glb, p2.key)

            # groomed() with synthetic hair spec (mocking Body.colours so zero real textures read)
            head_obj = fc.Head(p2, old_body.v, old_body.tri, old_body.uv, old_body.face, nose)
            fake_hair = {
                'masses': [{
                    'name': 'crown',
                    'take': [{'ball': [0.0, 10.0, 50.0, 70.0]}],
                    'small': 1, 'holes': 1, 'sink': 2.0, 'fair': 2,
                }],
            }
            with (
                mock.patch.object(core, 'settings', side_effect=lambda _i, kind: fake_hair if kind == 'hair' else {}),
                mock.patch.object(hair_groom.Body, 'colours', lambda self, pinned=True: np.full((len(self.v), 3), 20.0)),
            ):
                new_pts, hair_mask = check_head.groomed(p2, head_obj)
            self.assertTrue(hair_mask.any())
            self.assertEqual(new_pts.shape, old_body.v.shape)

            # compare() + summary() clean pass with mend spot + declared row (including idle row)
            face_cfg = {'mend': [{'at': [128.0, 128.0, 10.0], 'depth': 25.0}]}
            head_cfg = [
                {'area': 'cheek patch', 'why': 'sculpted', 'limit_mm': 5.0, 'centre': [30.0, 10.0, -5.0], 'radius_mm': 18.0},
                {'area': 'far away', 'why': 'idle test', 'limit_mm': 5.0, 'centre': [900.0, 900.0, 900.0], 'radius_mm': 5.0},
            ]
            def fake_settings(_i, kind):
                if kind == 'face':
                    return face_cfg
                if kind == 'head':
                    return head_cfg
                return {}

            with mock.patch.object(fc, 'origin', return_value=nose), mock.patch.object(core, 'settings', side_effect=fake_settings):
                rows, limit, changes, behind, extra, hd = check_head.compare(p2, old_body, old_body)
                clean_sum = check_head.summary(p2, rows, limit, changes, behind, extra, hd)
            self.assertEqual(clean_sum['faults'], [])
            self.assertGreater(clean_sum['covered_throat_points'], 0)
            self.assertGreater(clean_sum['points_inside_the_eyes'], 0)
            self.assertEqual(clean_sum['same_paint_percent'], 100.0)
            self.assertEqual(clean_sum['head_joint_mm'], 0.0)

            # Damaged head: missing cheek dent, added bump, shifted UVs, shifted joint, open hole near lips
            dmg_v = old_body.v.copy()
            q_all = hd.to_chart(dmg_v)
            # Push a cheek patch inward (missing > 2 mm) and pull forehead outward (added > 2 mm)
            cheek_sel = (np.hypot(q_all[:, 0] - 165.0, q_all[:, 1] - 150.0) < 16.0)
            forehead_sel = (np.hypot(q_all[:, 0] - 128.0, q_all[:, 1] - 70.0) < 15.0)
            dmg_v[cheek_sel, 1] += 0.008
            dmg_v[forehead_sel, 1] -= 0.008
            # Delete 2 triangles near mouth to create a skin hole
            lip_xy = face_mouth.line(p2.i, {}).mean(axis=0)
            tri_xy = hd.to_chart(old_body.v[old_body.tri]).mean(axis=1)[:, :2]
            drop = np.argsort(np.linalg.norm(tri_xy - lip_xy, axis=1))[:2]
            keep_tri = np.ones(len(old_body.tri), bool)
            keep_tri[drop] = False
            dmg_uv = old_body.uv[keep_tri].copy()
            dmg_uv[len(dmg_uv) // 8 :] += 0.35  # destroy >50% same_paint_percent while keeping top forehead matched
            dmg_body = SimpleNamespace(
                v=dmg_v, tri=old_body.tri[keep_tri], uv=dmg_uv, face=old_body.face[keep_tri],
                share=old_body.share, joint=old_body.joint + np.array([0.002, 0.0, 0.0]), rest=old_body.rest,
            )
            with mock.patch.object(fc, 'origin', return_value=nose), mock.patch.object(core, 'settings', return_value={}):
                d_rows, d_lim, d_ch, d_beh, d_ext, d_hd = check_head.compare(p2, old_body, dmg_body)
                dmg_sum = check_head.summary(p2, d_rows, d_lim, d_ch, d_beh, d_ext, d_hd)
            fault_text = '\n'.join(dmg_sum['faults'])
            self.assertIn('missing', fault_text)
            self.assertIn('added', fault_text)
            self.assertIn('only ', fault_text)
            self.assertIn('a hole in the skin', fault_text)
            self.assertIn('the head joint rests', fault_text)

            # Direct summary check for "the worst N" branch when over > seen
            q_250 = np.tile(np.array([[128.0, 128.0, 10.0]]), (250, 1))
            s_worst = check_head.summary(
                p2,
                [('missing', np.full(250, 'skin'), np.full(250, 5.0), q_250)],
                {'skin': 2.0}, [], {'skin': (200, 15)},
                dict(points=250, covered_throat_points=0, points_inside_the_eyes=0,
                     same_paint_percent=100.0, holes=[], head_joint_mm=0.0),
                hd,
            )
            self.assertIn('the worst 200', s_worst['faults'][0])

            # Hua Yan compare() covers non-LANDMARKS chart() and areas() paths
            with mock.patch.object(core, 'settings', return_value=[]):
                h_rows, h_lim, h_ch, h_beh, h_ext, h_hd = check_head.compare(hero, hero_body, hero_body)
                h_sum = check_head.summary(hero, h_rows, h_lim, h_ch, h_beh, h_ext, h_hd)
            self.assertEqual(h_sum['faults'], [])

            # attempt(): valid, LFS pointer, and corrupt GLB
            lfs_file = base / 'lfs.glb'
            lfs_file.write_bytes(b'version https://git-lfs.github.com/spec/v1\n')
            with mock.patch.object(audit_r2, 'first_glb', return_value=lfs_file):
                self.assertIn('LFS pointer', check_head.attempt((p2, new_glb)))

            with (
                mock.patch.object(audit_r2, 'first_glb', return_value=old_glb),
                mock.patch.object(fc, 'origin', return_value=nose),
                mock.patch.object(core, 'settings', side_effect=fake_settings),
            ):
                att = check_head.attempt((p2, new_glb))
            self.assertEqual(att['faults'], [])
            self.assertEqual(att['asset'], 'SK_SJ2_02_Pilot')

            # main(): empty folder, clean run with idle note, cache reuse + FAIL run
            out_json = base / 'head.json'
            empty_dir = base / 'empty_glbs'
            empty_dir.mkdir()
            with mock.patch.object(sys, 'argv', ['check_head.py', '--folder', str(empty_dir), '--out', str(out_json)]):
                with self.assertRaises(SystemExit) as cm:
                    check_head.main()
            self.assertIn('No SK_SJ2_', str(cm.exception))

            out_buf = io.StringIO()
            with (
                mock.patch.object(check_head, 'ProcessPoolExecutor', _SyncPool),
                mock.patch.object(audit_r2, 'first_glb', side_effect=lambda p: old_glb if p.i == 2 else hero_glb),
                mock.patch.object(fc, 'origin', return_value=nose),
                mock.patch.object(core, 'settings', side_effect=lambda i, kind: fake_settings(i, kind) if i == 2 else []),
                mock.patch.object(sys, 'argv', ['check_head.py', '--folder', str(new_glb.parent), '--out', str(out_json)]),
                contextlib.redirect_stdout(out_buf),
            ):
                with self.assertRaises(SystemExit) as cm:
                    check_head.main()
            self.assertEqual(cm.exception.code, False)
            self.assertIn('no point of the head lies in', out_buf.getvalue())
            self.assertEqual(len(json.loads(out_json.read_text(encoding='utf-8'))['residents']), 2)

            # Second main() run: --ids 3 (corrupt GLB) + --ids 2 (damaged GLB) while preserving cached 25
            _write_head_glb(new_glb, dmg_body, p2.key)
            (new_glb.parent / 'SK_SJ2_03_Shipwright.glb').write_bytes(b'not_glb')
            out_buf2 = io.StringIO()
            with (
                mock.patch.object(check_head, 'ProcessPoolExecutor', _SyncPool),
                mock.patch.object(audit_r2, 'first_glb', return_value=old_glb),
                mock.patch.object(fc, 'origin', return_value=nose),
                mock.patch.object(core, 'settings', return_value={}),
                mock.patch.object(sys, 'argv', ['check_head.py', '--folder', str(new_glb.parent), '--out', str(out_json), '--ids', '2', '3']),
                contextlib.redirect_stdout(out_buf2),
            ):
                with self.assertRaises(SystemExit) as cm:
                    check_head.main()
            self.assertEqual(cm.exception.code, True)
            self.assertIn('FAIL  SK_SJ2_03_Shipwright', out_buf2.getvalue())
            self.assertIn('FAIL  SK_SJ2_02_Pilot', out_buf2.getvalue())
            res_assets = {r['asset'] for r in json.loads(out_json.read_text(encoding='utf-8'))['residents']}
            self.assertEqual(res_assets, {'SK_SJ2_02_Pilot', 'SK_SJ2_25_HuaYan'})


# =============================================================================
# 10. check_hair_maps.py
# =============================================================================

class TestCheckHairMaps(unittest.TestCase):
    def _write_tiny_maps(self, root: Path, p, size: int = 32):
        folder = root / p.key
        folder.mkdir(parents=True, exist_ok=True)
        for face in (False, True):
            for tag in core.TAGS:
                name = f"T_SJ2_{p.key}{'_Face' if face else ''}_{tag}.png"
                if tag == 'MSK':
                    Image.new('L', (size, size), 100).save(folder / name)
                else:
                    Image.new('RGB', (size, size), (100, 100, 100)).save(folder / name)

    def test_nostril_or_lip_and_read(self):
        p = core.person(2)
        unit = p.height * fc.WINDOW / fc.UNITS * 1000.0
        to_mm = lambda x, y, d=2.0: [(x - 128.0) * unit, d, (128.0 - y) * unit]
        (ax, ay, *_), (bx, by, *_) = sorted(n[:4] for n in hair_maps.NOSTRILS[p.i - 1])
        left, right, seam, *_ = fc.LIPS[p.i]
        lip_x, lip_y = (left + right) / 2.0, float(np.mean(seam))
        pts = np.array([
            to_mm(ax, ay, 2.0),                        # nostril -> 1
            to_mm((ax + bx) / 2.0, (ay + by) / 2.0, 2.0),  # between nostrils -> 1
            to_mm(lip_x, lip_y, 2.0),                  # lips -> 2
            to_mm(128.0, 40.0, 2.0),                   # forehead -> 0
            to_mm(lip_x, lip_y, 60.0),                 # behind face (> 45 mm) -> 0
        ], dtype='d')
        np.testing.assert_array_equal(check_hair_maps.nostril_or_lip(p, pts), [1, 1, 2, 0, 0])

        with tempfile.TemporaryDirectory() as td:
            self._write_tiny_maps(Path(td), p, size=8)
            arr_rgb = check_hair_maps.read(Path(td), p, True, 'D')
            arr_gray = check_hair_maps.read(Path(td), p, False, 'MSK')
            self.assertEqual(arr_rgb.shape, (8, 8, 3))
            self.assertEqual(arr_rgb.dtype, np.int16)
            self.assertEqual(arr_gray.shape, (8, 8))

    def test_test_clean_faults_nobase_and_main(self):
        p = core.person(2)
        unit = p.height * fc.WINDOW / fc.UNITS * 1000.0
        to_mm = lambda x, y, d=2.0: np.array([(x - 128.0) * unit, d, (128.0 - y) * unit], dtype='d')
        (ax, ay, *_), _ = sorted(n[:4] for n in hair_maps.NOSTRILS[p.i - 1])
        left, right, seam, *_ = fc.LIPS[p.i]
        lip_x, lip_y = (left + right) / 2.0, float(np.mean(seam))
        # Build 4 triangles:
        #   0: face painted triangle covering nostril
        #   1: face painted triangle covering lip
        #   2: face UNPAINTED triangle (other piece)
        #   3: body triangle (slot=0, face=False not in painted)
        verts = np.array([
            to_mm(ax - 1.0, ay - 1.0), to_mm(ax + 1.0, ay - 1.0), to_mm(ax, ay + 1.0),
            to_mm(lip_x - 2.0, lip_y - 1.0), to_mm(lip_x + 2.0, lip_y - 1.0), to_mm(lip_x, lip_y + 1.0),
            to_mm(60.0, 60.0), to_mm(70.0, 60.0), to_mm(65.0, 70.0),
            to_mm(60.0, 220.0), to_mm(70.0, 220.0), to_mm(65.0, 230.0),
        ], dtype='d')
        tri = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]], dtype='i8')
        # Place each triangle cleanly in its own quadrant of a 32x32 UV image (V up -> row = (1 - v) * 32)
        uv = np.array([
            [[0.05, 0.95], [0.45, 0.95], [0.25, 0.55]],  # top-left: rows 2..14, cols 2..14
            [[0.55, 0.95], [0.95, 0.95], [0.75, 0.55]],  # top-right: rows 2..14, cols 18..30
            [[0.05, 0.45], [0.45, 0.45], [0.25, 0.05]],  # bottom-left: rows 18..30, cols 2..14
            [[0.55, 0.45], [0.95, 0.45], [0.75, 0.05]],  # bottom-right
        ], dtype='d')
        fake_mesh = {'v': verts, 'tri': tri, 'uv': uv, 'slot': np.array([1, 1, 1, 0], dtype='b')}
        painted_mask = np.array([True, True, False, False], dtype=bool)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work_dir = root / 'work'
            (work_dir / 'hair').mkdir(parents=True)
            base_dir = root / 'base'
            self._write_tiny_maps(base_dir, p, size=32)

            # 1. Person with no hair settings
            with mock.patch.object(core, 'settings', return_value={}):
                self.assertEqual(check_hair_maps.test((p.i, base_dir)), (p.i, 'no hair settings', []))

            # 2. Clean bake (changes nothing on nostrils/lips/other)
            def clean_bake(_person):
                hair_maps.texels(None, True, None, None, 32, painted_mask)

            with (
                mock.patch.object(core, 'WORK', work_dir),
                mock.patch.object(core, 'MAPS', core.MAPS),
                mock.patch.object(core, 'settings', return_value={'masses': []}),
                mock.patch.object(hair_maps, 'texels', return_value=None),
                mock.patch.object(hair_maps, 'bake', side_effect=clean_bake),
                mock.patch.object(hair_mesh, 'load', return_value=fake_mesh),
            ):
                self.assertEqual(check_hair_maps.test((p.i, base_dir)), (p.i, '', []))

            # 3. Faulty bake touching nostril (top-left), lip (top-right), and unpainted piece (bottom-left)
            def faulty_bake(person):
                hair_maps.texels(None, True, None, None, 32, painted_mask)
                for tag in ('D', 'MSK'):
                    fp = core.MAPS / person.key / f"T_SJ2_{person.key}_Face_{tag}.png"
                    im = Image.open(fp)
                    arr = np.asarray(im).copy()
                    arr[6:10, 6:10] = 140     # nostril tri
                    arr[6:10, 22:26] = 140    # lip tri
                    arr[22:26, 6:10] = 140    # unpainted tri
                    Image.fromarray(arr, im.mode).save(fp)

            with (
                mock.patch.object(core, 'WORK', work_dir),
                mock.patch.object(core, 'MAPS', core.MAPS),
                mock.patch.object(core, 'settings', return_value={'masses': []}),
                mock.patch.object(hair_maps, 'texels', return_value=None),
                mock.patch.object(hair_maps, 'bake', side_effect=faulty_bake),
                mock.patch.object(hair_mesh, 'load', return_value=fake_mesh),
            ):
                idx, note, faults = check_hair_maps.test((p.i, base_dir))
            self.assertEqual((idx, note), (p.i, ''))
            joined = '\n'.join(faults)
            self.assertIn('nostrils:', joined)
            self.assertIn('lips:', joined)
            self.assertIn('other pieces:', joined)
            self.assertIn('Face_D', joined)
            self.assertIn('Face_MSK', joined)

            # 4. No --base branch: uses core.seed_maps + face_maps.bake
            fake_face_maps = ModuleType('face_maps')
            baked_ids = []
            fake_face_maps.bake = lambda person: baked_ids.append(person.i)
            with (
                mock.patch.object(core, 'WORK', work_dir),
                mock.patch.object(core, 'MAPS', core.MAPS),
                mock.patch.object(core, 'settings', return_value={'masses': []}),
                mock.patch.object(core, 'seed_maps', side_effect=lambda person, force=False: self._write_tiny_maps(core.MAPS, person, size=32)),
                mock.patch.dict(sys.modules, {'face_maps': fake_face_maps}),
                mock.patch.object(hair_maps, 'texels', return_value=None),
                mock.patch.object(hair_maps, 'bake', side_effect=clean_bake),
                mock.patch.object(hair_mesh, 'load', return_value=fake_mesh),
            ):
                self.assertEqual(check_hair_maps.test((p.i, None)), (p.i, '', []))
            self.assertEqual(baked_ids, [p.i])

            # 5. CLI main(): both ok and FAIL exit codes
            out_buf = io.StringIO()
            with (
                mock.patch.object(check_hair_maps, 'ProcessPoolExecutor', _SyncPool),
                mock.patch.object(check_hair_maps, 'test', side_effect=[(2, '', []), (3, '', ['lips: 4 texels of Face_D'])]),
                mock.patch.object(sys, 'argv', ['check_hair_maps.py', '--ids', '2', '3', '--base', str(base_dir)]),
                contextlib.redirect_stdout(out_buf),
            ):
                with self.assertRaises(SystemExit) as cm:
                    check_hair_maps.main()
            self.assertEqual(cm.exception.code, True)
            self.assertIn('02 ok', out_buf.getvalue())
            self.assertIn('03 FAIL  lips: 4 texels of Face_D', out_buf.getvalue())


if __name__ == '__main__':
    unittest.main()
