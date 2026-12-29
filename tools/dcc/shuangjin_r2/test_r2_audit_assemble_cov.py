"""Self-contained pure-Python unit tests for 9 shuangjin_r2 core/audit/assemble/hero modules.

Covers (zero repo LFS/binary reads, synthetic temp fixtures only):
1. audit_r2.py
2. assemble.py
3. bake.py
4. check_seen.py
5. rig_retarget.py
6. hair_keys.py
7. hero_core.py
8. hero_marks.py
9. hero_part.py
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import zlib

import numpy as np
from PIL import Image

R2_DIR = Path(__file__).resolve().parent
if str(R2_DIR) not in sys.path:
    sys.path.insert(0, str(R2_DIR))

import assemble  # noqa: E402
import audit_r2  # noqa: E402
import bake  # noqa: E402
import check_seen  # noqa: E402
import core  # noqa: E402
import face_chart as fc  # noqa: E402
import hair_keys  # noqa: E402
import hero_core as hc  # noqa: E402
import hero_marks  # noqa: E402
import hero_part  # noqa: E402
import pose_rig  # noqa: E402
import rig_retarget  # noqa: E402
import rig_skin  # noqa: E402
import slot  # noqa: E402


# ---------------------------------------------------------------------------
# Shared synthetic fixture helpers
# ---------------------------------------------------------------------------

class _SyncPool:
    """Deterministic in-process ProcessPoolExecutor replacement."""

    last_init: dict = {}

    def __init__(self, max_workers=None, initializer=None, initargs=()):
        _SyncPool.last_init = {
            'max_workers': max_workers,
            'initializer': initializer,
            'initargs': initargs,
        }

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def map(self, fn, iterable):
        return list(map(fn, iterable))


def _png_header_bytes(width: int, height: int, tag: bytes = b'') -> bytes:
    """Fast valid PNG header + optional tEXt payload for header/size/hash checks."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data) & 0xFFFFFFFF
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', crc)

    ihdr = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
    parts = [b'\x89PNG\r\n\x1a\n', chunk(b'IHDR', ihdr)]
    if tag:
        parts.append(chunk(b'tEXt', b'id\x00' + tag))
    parts.append(chunk(b'IEND', b''))
    return b''.join(parts)


def _pack_glb(doc: dict, bin_data: bytes) -> bytes:
    json_raw = json.dumps(doc, separators=(',', ':')).encode('utf-8')
    json_raw += b' ' * ((4 - len(json_raw) % 4) % 4)
    bin_raw = bin_data + b'\x00' * ((4 - len(bin_data) % 4) % 4)
    total = 12 + 8 + len(json_raw) + 8 + len(bin_raw)
    return (
        struct.pack('<4sII', b'glTF', 2, total)
        + struct.pack('<I4s', len(json_raw), b'JSON')
        + json_raw
        + struct.pack('<I4s', len(bin_raw), b'BIN\0')
        + bin_raw
    )


class _GlbBuilder:
    """Compact synthetic glTF 2.0 binary builder."""

    def __init__(self):
        self.buf = bytearray()
        self.views: list[dict] = []
        self.accessors: list[dict] = []

    def add_view(self, raw: bytes) -> int:
        pad = (4 - len(self.buf) % 4) % 4
        self.buf.extend(b'\x00' * pad)
        offset = len(self.buf)
        self.buf.extend(raw)
        self.views.append({'buffer': 0, 'byteOffset': offset, 'byteLength': len(raw)})
        return len(self.views) - 1

    def add_accessor(self, arr: np.ndarray, comp_type: int, acc_type: str, bounds: bool = False) -> int:
        view_idx = self.add_view(np.ascontiguousarray(arr).tobytes())
        acc: dict = {
            'bufferView': view_idx,
            'componentType': comp_type,
            'count': int(len(arr)),
            'type': acc_type,
        }
        if bounds:
            acc['min'] = np.min(arr, axis=0).tolist()
            acc['max'] = np.max(arr, axis=0).tolist()
        self.accessors.append(acc)
        return len(self.accessors) - 1


def _build_tri_primitive(
    b: _GlbBuilder,
    tri_count: int,
    mat_idx: int,
    with_target: bool = False,
) -> dict:
    n_verts = tri_count * 3
    pos = np.zeros((n_verts, 3), dtype='<f4')
    for k in range(tri_count):
        base = k * 3
        x0 = k * 0.02
        pos[base] = (x0, 0.0, 0.0)
        pos[base + 1] = (x0 + 0.01, 0.0, 0.0)
        pos[base + 2] = (x0, 0.01, 0.0)
    nrm = np.tile(np.array([0.0, 0.0, 1.0], dtype='<f4'), (n_verts, 1))
    tan = np.tile(np.array([1.0, 0.0, 0.0, 1.0], dtype='<f4'), (n_verts, 1))
    uv = np.tile(np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]], dtype='<f4'), (tri_count, 1))
    jnt = np.zeros((n_verts, 4), dtype='<u2')
    wgt = np.tile(np.array([1.0, 0.0, 0.0, 0.0], dtype='<f4'), (n_verts, 1))
    idx = np.arange(n_verts, dtype='<u2')
    attrs = {
        'POSITION': b.add_accessor(pos, 5126, 'VEC3', bounds=True),
        'NORMAL': b.add_accessor(nrm, 5126, 'VEC3'),
        'TANGENT': b.add_accessor(tan, 5126, 'VEC4'),
        'TEXCOORD_0': b.add_accessor(uv, 5126, 'VEC2'),
        'JOINTS_0': b.add_accessor(jnt, 5123, 'VEC4'),
        'WEIGHTS_0': b.add_accessor(wgt, 5126, 'VEC4'),
    }
    prim: dict = {'attributes': attrs, 'indices': b.add_accessor(idx, 5123, 'SCALAR'), 'material': mat_idx}
    if with_target:
        delta = np.zeros((n_verts, 3), dtype='<f4')
        delta[:, 1] = 0.005
        prim['targets'] = [{'POSITION': b.add_accessor(delta, 5126, 'VEC3')}]
    return prim


def _build_glb_doc(
    *,
    joint_names: list[str] | None = None,
    extra_joints: list[str] = (),
    material_names: list[str] = ('M_SJ2_EyeWet',),
    embedded_images: dict[str, bytes] | None = None,
    mesh_tris: list[tuple[str, int]] = (('Body', 20),),
    with_target: bool = True,
) -> tuple[dict, bytes]:
    """Build a valid glTF 2.0 (doc, bin_bytes) pair in memory."""
    b = _GlbBuilder()
    names = list(joint_names) if joint_names is not None else [f'j_{k:02d}' for k in range(audit_r2.JOINTS)]
    all_joints = names + list(extra_joints)
    nodes = [{'name': all_joints[0], 'children': list(range(1, len(all_joints)))}]
    nodes.extend({'name': n} for n in all_joints[1:])
    meshes = []
    scene_nodes = [0]
    for m_idx, (m_name, tri_cnt) in enumerate(mesh_tris):
        mat_i = min(m_idx, len(material_names) - 1)
        prim = _build_tri_primitive(b, tri_cnt, mat_i, with_target=with_target and m_idx == 0)
        mesh: dict = {'name': m_name, 'primitives': [prim]}
        if with_target and m_idx == 0:
            mesh['extras'] = {'targetNames': ['Blink']}
        meshes.append(mesh)
        scene_nodes.append(len(nodes))
        nodes.append({'name': m_name, 'mesh': m_idx, 'skin': 0})
    ibm = np.tile(np.eye(4, dtype='<f4').ravel(), (len(all_joints), 1))
    ibm_acc = b.add_accessor(ibm, 5126, 'MAT4')
    images = []
    for img_name, img_bytes in (embedded_images or {}).items():
        view_idx = b.add_view(img_bytes)
        images.append({'name': img_name, 'mimeType': 'image/png', 'bufferView': view_idx})
    doc = {
        'asset': {'version': '2.0'},
        'buffers': [{'byteLength': len(b.buf)}],
        'bufferViews': b.views,
        'accessors': b.accessors,
        'meshes': meshes,
        'nodes': nodes,
        'skins': [{'joints': list(range(len(all_joints))), 'inverseBindMatrices': ibm_acc}],
        'materials': [{'name': n} for n in material_names],
        'textures': [],
        'images': images,
        'scenes': [{'nodes': scene_nodes}],
    }
    return doc, bytes(b.buf)


def _make_clean_glb(path: Path, **kwargs) -> bytes:
    """Create a valid glTF 2.0 binary file passing check_gltf.check() with zero errors/warnings."""
    doc, bin_bytes = _build_glb_doc(**kwargs)
    raw = _pack_glb(doc, bin_bytes)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class _ReconfigurableIO(io.StringIO):
    """StringIO supporting TextIOWrapper.reconfigure() for CLI stdout capture."""

    def reconfigure(self, **_kwargs):
        return None


def _write_file(path: Path, data: bytes | str, hashes: dict[Path, str] | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = data.encode('utf-8') if isinstance(data, str) else data
    path.write_bytes(raw)
    if hashes is not None:
        hashes[path] = _sha256_bytes(raw)
    return path


def _resident_limits(parts: tuple[str, ...] = ('Body',)) -> dict:
    limits = {}
    for label, most in audit_r2.ROWS.items():
        if most is None:
            limits[label] = {'ok': True, 'value': True}
        else:
            limits[label] = {'ok': True, 'value': 0.0, 'limit': 1.0 if label == audit_r2.BLINK else most}
    for part in parts:
        for tmpl, most in audit_r2.TURNED.items():
            label = tmpl.format(part)
            limits[label] = {'ok': True, 'value': True} if most is None else {'ok': True, 'value': 0.0, 'limit': most}
    return limits


def _resident_check_report(
    paths: dict[str, Path],
    sums: dict[Path, str],
    *,
    blender_ver: str = '5.2.5',
    role: str = audit_r2.ROLE,
    full_tris: int = 20,
    act_clip: bool = False,
) -> dict:
    clips_native = {c: {'frames': 61} for c in sorted(audit_r2.CLIPS)}
    clip_files = {c: {} for c in sorted(audit_r2.CLIPS)}
    if act_clip:
        clips_native['Act'] = {'frames': 361}
        clip_files['Act'] = {'face_curves': 12}
    return {
        'passed': True,
        'faults': [],
        'made_with': {'built_with': blender_ver, 'blender': blender_ver, 'role': role},
        'sha256': {f'{f.parent.name}/{f.name}': sums[f] for k, f in paths.items() if k != 'checks'},
        'native': {
            'sole_error_mm': [0.02, 0.03],
            'opposite_leg': 0.0,
            'poses': {pose: {'stretched_percent': 0.05} for pose in audit_r2.POSES},
            'twists_without_skin': [],
            'retarget': {'check': {'wrist_difference_mm': 1.2, 'stretched_percent': 0.04}},
            'parts': {'Body': {'triangles': full_tris}},
            'gear': {'comes_apart': {'mm': 1.5, 'pose': 'walk'}, 'in_the_air': []},
            'clips': clips_native,
        },
        'glb': {'parts': {'Body': {'bounds_error_mm': 0.05, 'shapes': 51}, 'Mouth': {'bounds_error_mm': 0.02}}},
        'fbx': {'parts': {'Body': {'bounds_error_mm': 0.05}}},
        'levels': {
            'LOD1': {'triangles': int(round(full_tris * 0.45)), 'body_bounds_change_mm': 0.5, 'outline_mm': 1.2},
            'LOD2': {'triangles': int(round(full_tris * 0.15)), 'body_bounds_change_mm': 0.8, 'outline_mm': 3.5},
        },
        'clip_files': clip_files,
        'limits': _resident_limits(('Body',)),
    }


def _hero_delivery_report(who: str, paths: dict[str, Path], sums: dict[Path, str], clip_path: Path) -> dict:
    same_ok = {'point_mm': 0.0005, 'uv': 1e-7, 'normal_degrees': 0.01}
    return {
        'made_with': {'built_with': '5.2.3', 'blender': '5.2.3', 'role': audit_r2.ROLE},
        f'FBX/{who}.fbx': {
            'sha256': sums[paths['FBX']],
            'difference': dict(same_ok),
            'bones': audit_r2.JOINTS,
            'parts': {f'{who}_Body': 16, f'{who}_Mouth': 4},
            'face_shapes': 51,
        },
        f'LOD1/{who}.fbx': {
            'sha256': sums[paths['LOD1']],
            'difference': dict(same_ok),
            'bones': audit_r2.JOINTS,
            'parts': {f'{who}_Body': 7, f'{who}_Mouth': 2},
        },
        f'LOD2/{who}.fbx': {
            'sha256': sums[paths['LOD2']],
            'difference': dict(same_ok),
            'bones': audit_r2.JOINTS,
            'parts': {f'{who}_Body': 2, f'{who}_Mouth': 1},
        },
        f'GLB/{who}.glb': {'sha256': sums[paths['GLB']], 'bounds_error_mm': 0.05},
        f'Clips/{clip_path.name}': {
            'sha256': sums[clip_path],
            'frames': 361,
            'fps': 30.0,
            'face_curves': 12,
            'joint_error_mm': 0.2,
            'face_curve_error': 0.001,
        },
        'native': {
            'sha256': sums[paths['native']],
            'sole_error_mm': [0.4, 0.5],
            'opposite_leg': 0.0,
            'twists_without_skin': [],
            'poses': {p: {'skin_percent': 0.05, 'costume_percent': 0.35} for p in audit_r2.POSES},
            'locked': {
                'mesh': {'faults': [], 'changed_skin_points': 8, 'touching_costume': 0},
                'touching': {'faults': [], 'points': 64},
                'texels': {'faults': []},
            },
        },
        'levels': {
            'LOD1': {'body_bounds_change_mm': 0.4, 'outline_mm': 1.5},
            'LOD2': {'body_bounds_change_mm': 0.9, 'outline_mm': 4.0},
        },
    }


def _populate_complete_r2_tree(root: Path, resident_p: SimpleNamespace) -> dict:
    """Create a complete, clean synthetic R2 + Pinned repository layout inside `root`."""
    pinned_art = root / 'ArtSource' / 'Characters' / 'Shuangjin'
    pinned_stage = root / 'Staging' / 'Characters' / 'Shuangjin'
    art = root / 'ArtSource' / 'Characters' / 'ShuangjinR2'
    stage = root / 'Staging' / 'Characters' / 'ShuangjinR2'
    p_hashes: dict[Path, str] = {}
    r_hashes: dict[Path, str] = {}

    # 1. Pinned first-pass assets & manifest
    p1_glb = pinned_stage / 'GLB' / f'{resident_p.stem}.glb'
    p1_glb_bytes = _make_clean_glb(p1_glb, mesh_tris=[('Body', 20)])
    p_hashes[p1_glb] = _sha256_bytes(p1_glb_bytes)
    h_glb = pinned_stage / 'HuaYan' / 'SK_HuaYan_Shuangjin.glb'
    h_glb_bytes = _make_clean_glb(h_glb, mesh_tris=[('Body', 20)])
    p_hashes[h_glb] = _sha256_bytes(h_glb_bytes)
    pinned_tex = {}
    for folder, start in (
        (pinned_stage / 'HuaYan' / 'Textures', 'T_HuaYan_Jewelry'),
        (pinned_stage / 'HuaYan' / 'Textures', 'T_HuaYan_HairCard'),
        (pinned_stage / 'Textures', 'T_SJ_Damask'),
    ):
        for tag in ('D', 'N', 'ORM'):
            fp = folder / f'{start}_{tag}.png'
            raw = _png_header_bytes(64, 64, f'{start}_{tag}'.encode())
            _write_file(fp, raw, p_hashes)
            pinned_tex[fp.stem] = raw

    # Include an LFS pointer and a CRLF-normalized text file in pinned manifest to test pinned()
    lfs_target_sha = 'a' * 64
    lfs_ptr = f'version https://git-lfs.github.com/spec/v1\noid sha256:{lfs_target_sha}\nsize 123\n'
    lfs_file = _write_file(pinned_art / 'rig' / 'pointer.blend', lfs_ptr)
    p_hashes[lfs_file] = lfs_target_sha
    txt_file = _write_file(pinned_art / 'notes.txt', 'line1\nline2\n')
    p_hashes[txt_file] = _sha256_bytes(b'line1\r\nline2\r\n')

    manifest_lines = [f'{sha}  {fp.relative_to(root).as_posix()}' for fp, sha in sorted(p_hashes.items())]
    pinned_manifest_text = '\n'.join(manifest_lines) + '\n'
    _write_file(pinned_art / 'files.sha256', pinned_manifest_text)
    pinned_manifest_sha = _sha256_bytes(pinned_manifest_text.encode('utf-8'))
    _write_file(
        root / 'docs' / 'character-model-standard.md',
        f'The manifest (files.sha256) has SHA-256 `{pinned_manifest_sha}`.\n',
    )

    # 2. Shared R2 fold textures & tiles.json
    for shared in sorted(audit_r2.FOLDS):
        _write_file(stage / 'Textures' / shared, _png_header_bytes(64, 64, shared.encode()), r_hashes)
    _write_file(stage / 'Textures' / 'tiles.json', '{"Drape": 0.72}\n', r_hashes)

    # 3. Resident R2 files (face textures for 2K rule, rig, GLB, FBX/LODs, clips, check report)
    r_who = core.stem(resident_p)
    r_tex_dir = stage / 'Textures' / resident_p.key
    r_imgs = {}
    for tag in ('D', 'N', 'ORM', 'MSK'):
        fn = f'T_SJ2_{resident_p.key}_Face_{tag}.png'
        raw = _png_header_bytes(2048, 2048, fn.encode())
        _write_file(r_tex_dir / fn, raw, r_hashes)
        r_imgs[Path(fn).stem] = raw

    r_paths = {
        'native': art / 'rig' / f'{r_who}.blend',
        'checks': art / 'checks' / f'{r_who}.json',
        'GLB': stage / 'GLB' / f'{r_who}.glb',
        'FBX': stage / 'FBX' / f'{r_who}.fbx',
        'LOD1': stage / 'LOD1' / f'{r_who}.fbx',
        'LOD2': stage / 'LOD2' / f'{r_who}.fbx',
    }
    _write_file(r_paths['native'], b'BLENDER-v502synthetic', r_hashes)
    for k in ('FBX', 'LOD1', 'LOD2'):
        _write_file(r_paths[k], b'Kaydara FBX Binary  \x00' + k.encode(), r_hashes)
    r_glb_raw = _make_clean_glb(
        r_paths['GLB'],
        extra_joints=['aux_hem'],
        material_names=[f'M_SJ2_{resident_p.key}_Face', 'M_SJ2_EyeWet'],
        embedded_images=r_imgs,
        mesh_tris=[('Body', 20)],
    )
    r_hashes[r_paths['GLB']] = _sha256_bytes(r_glb_raw)
    for clip in sorted(audit_r2.CLIPS):
        _write_file(stage / 'Clips' / f'A_{r_who}_{clip}.fbx', b'Kaydara FBX Binary  \x00' + clip.encode(), r_hashes)

    # 4. Hero (Hua Yan) R2 files
    h_who = core.stem(audit_r2.HERO)
    h_imgs = dict(pinned_tex)
    for tag in ('DA', 'HRT'):
        fn = f'T_SJ2_Hair_{tag}.png'
        raw = _png_header_bytes(256, 256, fn.encode())
        _write_file(stage / 'Textures' / fn, raw, r_hashes)
        h_imgs[Path(fn).stem] = raw
    for tag in ('D', 'N', 'ORM', 'MSK'):
        fn = f'T_HuaYan_Body_{tag}.png'
        size = 4096 if tag == 'D' else 256
        raw = _png_header_bytes(size, size, fn.encode())
        _write_file(stage / 'Textures' / audit_r2.HERO.key / fn, raw, r_hashes)
        h_imgs[Path(fn).stem] = raw

    h_paths = {
        'native': art / 'rig' / f'{h_who}.blend',
        'checks': art / 'checks' / f'{h_who}.json',
        'GLB': stage / 'GLB' / f'{h_who}.glb',
        'FBX': stage / 'FBX' / f'{h_who}.fbx',
        'LOD1': stage / 'LOD1' / f'{h_who}.fbx',
        'LOD2': stage / 'LOD2' / f'{h_who}.fbx',
    }
    _write_file(h_paths['native'], b'\x28\xb5\x2f\xfdzstd-hero-blend', r_hashes)
    for k in ('FBX', 'LOD1', 'LOD2'):
        _write_file(h_paths[k], b'Kaydara FBX Binary  \x00hero' + k.encode(), r_hashes)
    h_glb_raw = _make_clean_glb(
        h_paths['GLB'],
        material_names=[
            'M_SJ2_HuaYan_Hair',
            'M_SJ_HuaYan_Body',
            'M_SJ_HuaYan_Jewelry',
            'M_SJ_HuaYan_HairCard',
            'M_SJ_Damask',
        ],
        embedded_images=h_imgs,
        mesh_tris=[(f'{h_who}_Body', 16), (f'{h_who}_Mouth', 4)],
    )
    r_hashes[h_paths['GLB']] = _sha256_bytes(h_glb_raw)
    h_clip = _write_file(stage / 'Clips' / f'A_{h_who}_Act.fbx', b'Kaydara FBX Binary  \x00heroact', r_hashes)

    # Write check reports using in-memory hashes (zero redundant file reads)
    r_report = _resident_check_report(r_paths, r_hashes)
    _write_file(r_paths['checks'], json.dumps(r_report, indent=1) + '\n', r_hashes)
    h_report = _hero_delivery_report(h_who, h_paths, r_hashes, h_clip)
    _write_file(h_paths['checks'], json.dumps(h_report, indent=1) + '\n', r_hashes)

    # 5. Cast-level evidence reports
    r_glb_sha, h_glb_sha = r_hashes[r_paths['GLB']], r_hashes[h_paths['GLB']]
    p1_sha, h1_sha = p_hashes[p1_glb], p_hashes[h_glb]
    _write_file(art / 'khronos.json', json.dumps({'files': [
        {'file': r_paths['GLB'].name, 'errors': 0, 'warnings': 0, 'sha256': r_glb_sha},
        {'file': h_paths['GLB'].name, 'errors': 0, 'warnings': 0, 'sha256': h_glb_sha},
    ]}) + '\n', r_hashes)
    _write_file(art / 'hair.json', json.dumps({'residents': [
        {'asset': r_who, 'max_floating_mm': 0.3, 'max_sunk_mm': 0.4, 'reversed_normals': 0, 'warnings': [], 'sha256': r_glb_sha},
        {'asset': h_who, 'max_floating_mm': 0.2, 'max_sunk_mm': 0.3, 'reversed_normals': 0, 'warnings': [], 'sha256': h_glb_sha},
    ]}) + '\n', r_hashes)
    _write_file(art / 'head.json', json.dumps({'residents': [
        {'asset': r_who, 'sha256': r_glb_sha, 'first_pass_sha256': p1_sha, 'faults': []},
        {'asset': h_who, 'sha256': h_glb_sha, 'first_pass_sha256': h1_sha, 'faults': []},
    ]}) + '\n', r_hashes)
    _write_file(art / 'retarget.json', json.dumps({'residents': [{'asset': r_who}]}) + '\n', r_hashes)
    _write_file(art / 'unreal.json', json.dumps({'residents': [
        {'asset': r_who, 'joints': audit_r2.JOINTS + 1, 'lods': 3, 'material_slots': ['M'],
         'fbx_sha256': {r_paths[k].relative_to(root).as_posix(): r_hashes[r_paths[k]] for k in ('FBX', 'LOD1', 'LOD2')}},
        {'asset': h_who, 'joints': audit_r2.JOINTS, 'lods': 3, 'slots': ['M']},
    ]}) + '\n', r_hashes)
    _write_file(art / 'poses.json', json.dumps({'residents': [
        {'asset': r_who, 'max_joint_error_mm': 0.4,
         'fbx_sha256': {f.relative_to(root).as_posix(): h for f, h in r_hashes.items()
                        if f.parent == stage / 'Clips' and f.name.startswith(f'A_{r_who}_')}},
        {'asset': h_who, 'max_joint_error_mm': 0.3},
    ]}) + '\n', r_hashes)

    # 6. R2 manifest
    r2_manifest = '\n'.join(
        f'{sha}  {p.relative_to(root).as_posix()}' for p, sha in sorted(r_hashes.items())
    ) + '\n'
    _write_file(art / 'files.sha256', r2_manifest)

    return {
        'root': root,
        'pinned_art': pinned_art,
        'pinned_stage': pinned_stage,
        'art': art,
        'stage': stage,
        'r_who': r_who,
        'h_who': h_who,
        'r_paths': r_paths,
        'h_paths': h_paths,
        'h_clip': h_clip,
        'r_hashes': r_hashes,
        'r_report': r_report,
        'h_report': h_report,
    }


# ---------------------------------------------------------------------------
# 1. audit_r2.py tests
# ---------------------------------------------------------------------------

class TestAuditR2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._shared_tmp = tempfile.TemporaryDirectory()
        cls.p1 = SimpleNamespace(i=1, key='TestNPC', stem='SK_SJ_01_TestNPC')
        cls.shared_layout = _populate_complete_r2_tree(Path(cls._shared_tmp.name), cls.p1)

    @classmethod
    def tearDownClass(cls):
        cls._shared_tmp.cleanup()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.reset_state()
        self.addCleanup(self.reset_state)

    @staticmethod
    def reset_state():
        audit_r2.faults.clear()
        audit_r2.notes.clear()
        audit_r2.bones.clear()
        audit_r2.built.clear()

    def _patch_core_paths(self, layout: dict):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(mock.patch.object(core, 'ROOT', layout['root']))
        stack.enter_context(mock.patch.object(core, 'PINNED_ART', layout['pinned_art']))
        stack.enter_context(mock.patch.object(core, 'PINNED_STAGE', layout['pinned_stage']))
        stack.enter_context(mock.patch.object(core, 'ART', layout['art']))
        stack.enter_context(mock.patch.object(core, 'STAGE', layout['stage']))
        stack.enter_context(mock.patch.object(core, 'PEOPLE', [self.p1]))
        stack.enter_context(mock.patch.object(core, 'settings', return_value={}))
        return stack

    def test_pure_helpers_worst_judge_slots_and_read(self):
        with mock.patch.object(core, 'ROOT', self.root):
            missing = self.root / 'missing.json'
            self.assertIsNone(audit_r2.read(missing))
            self.assertEqual(len(audit_r2.faults), 1)
            bad = _write_file(self.root / 'bad.json', '{not json')
            self.assertIsNone(audit_r2.read(bad))
            self.assertIn('not valid JSON', audit_r2.faults[-1][1])
            good = _write_file(self.root / 'good.json', '{"a": {"b": 3}}')
            self.assertEqual(audit_r2.dig(audit_r2.read(good), 'a', 'b'), 3)
            self.assertIsNone(audit_r2.dig(None, 'a'))

        self.assertEqual(audit_r2.worst({'mm': 2.5, 'pose': 'walk'}, 'comes_apart'), 2.5)
        self.assertEqual(audit_r2.worst(['a', 'b'], 'in_the_air'), 2)
        self.assertEqual(audit_r2.worst({'x': -4.2, 'y': 1.0}), 4.2)
        self.assertEqual(audit_r2.worst([-3, 2]), 3)
        self.assertEqual(audit_r2.worst(-5.5), 5.5)
        self.assertIsNone(audit_r2.worst(True))
        self.assertIsNone(audit_r2.worst(['bad']))
        self.assertIsNone(audit_r2.worst([]))

        # judge() covers boolean rows, hair knot exception, over-loose limit, value > limit, malformed
        self.assertEqual(audit_r2.judge('x', {'ok': True, 'value': True}, None), '')
        self.assertEqual(audit_r2.judge('x', {'ok': False, 'value': False}, None), 'is not so')
        self.assertIsNone(audit_r2.judge('x', {'ok': 'yes'}, None))
        self.assertIsNone(audit_r2.judge('x', {'ok': True, 'value': True, 'limit': 5}, 5.0))
        self.assertEqual(audit_r2.judge(audit_r2.HEIGHT, {'ok': True, 'value': 10.0, 'limit': 12.0, 'reason': 'hair knot'}, 5.0), '')
        self.assertIn('at most 12', audit_r2.judge(audit_r2.HEIGHT, {'ok': True, 'value': 10.0, 'limit': 15.0, 'reason': 'hair knot'}, 5.0))
        self.assertIn('limit 5', audit_r2.judge(audit_r2.HEIGHT, {'ok': False, 'value': 6.0, 'limit': 5.0}, 5.0))

        self.assertEqual(audit_r2.under_skin(core.stem(audit_r2.HERO)), 1.)
        self.assertEqual(audit_r2.under_skin('SK_SJ2_01_TestNPC'), 1.)

        known = audit_r2.slots()
        self.assertEqual(known['EyeWet'], [set()])
        self.assertIn({'D', 'N', 'ORM', 'MSK', 'CLS'}, known['<Key>'])
        self.assertIn({'DA', 'HRT'}, known['HuaYan_Hair'])

    def test_knot_reason_belongs_to_the_same_height_measurement(self):
        row = {'ok': True, 'value': 8.6, 'limit': 12.}
        height = {'highest': 'Hair', 'error_mm': 8.6, 'reason': 'hair knot'}

        def verdict(native):
            measured = audit_r2.height_row({'native': {'height': native}}, row)
            return audit_r2.judge(audit_r2.HEIGHT, measured, 5.)

        self.assertEqual(verdict(height), '')
        for change in ({'highest': 'Body'}, {'error_mm': 8.5}, {'reason': 'other'}):
            self.assertIn('at most 5', verdict({**height, **change}))
        self.assertNotIn('reason', row)

    def test_lab_shared_and_helper_joints_must_both_match(self):
        self.assertTrue(audit_r2.same_skeleton({'joints': 90}, 90))
        self.assertTrue(audit_r2.same_skeleton({'joints': 89, 'helpers': 1}, 90))
        for bad in ({'joints': 88, 'helpers': 2}, {'joints': 89, 'helpers': True},
                    {'joints': 89, 'helpers': 2}, {'joints': 90, 'helpers': 0}):
            self.assertFalse(audit_r2.same_skeleton(bad, 90))

    def test_lab_must_follow_every_export_even_when_joint_counts_agree(self):
        self._patch_core_paths(self.shared_layout)
        paths = audit_r2.expected(self.p1)
        objs = [paths[k] for k in ('FBX', 'LOD1', 'LOD2')]
        clips = [core.STAGE / 'Clips' / f'A_{core.stem(self.p1)}_{c}.fbx' for c in ('Walk', 'Act')]
        sums = {p: str(i) for i, p in enumerate(objs + clips)}

        def row(files):
            return {'fbx_sha256': {audit_r2.name(p): sums[p] for p in files}}

        mesh, poses = row(objs), row(clips)
        poses['fbx_sha256']['Saved/Stand.fbx'] = 'lab-only'
        self.assertTrue(audit_r2.import_matches(self.p1, mesh, poses, sums))
        for p in sums:
            self.assertFalse(audit_r2.import_matches(self.p1, mesh, poses, {**sums, p: 'replaced'}))
        self.assertFalse(audit_r2.import_matches(self.p1, mesh, row(clips[:1]), sums))
        self.assertFalse(audit_r2.import_matches(self.p1, {}, poses, sums))

    def test_main_clean_pass_and_list_mode(self):
        layout = self.shared_layout
        self._patch_core_paths(layout)

        # --list mode on tiny isolated dir prints manifest without faults
        tiny_art = self.root / 'list_art'
        tiny_stage = self.root / 'list_stage'
        _write_file(tiny_art / 'a.json', '{}\n')
        _write_file(tiny_stage / 'b.txt', 'ok\n')
        out_list = _ReconfigurableIO()
        with mock.patch.object(core, 'ROOT', self.root), \
             mock.patch.object(core, 'ART', tiny_art), \
             mock.patch.object(core, 'STAGE', tiny_stage), \
             mock.patch.object(sys, 'argv', ['audit_r2.py', '--list']), \
             contextlib.redirect_stdout(out_list):
            audit_r2.main()
        lines = [ln for ln in out_list.getvalue().splitlines() if ln]
        self.assertEqual(len(lines), 2)
        self.assertTrue(all('  ' in ln for ln in lines))

        # Full audit passes cleanly with 0 faults and Hua Yan's locked costume notes
        out_pass = io.StringIO()
        with mock.patch.object(sys, 'argv', ['audit_r2.py']), contextlib.redirect_stdout(out_pass):
            with self.assertRaises(SystemExit) as cm:
                audit_r2.main()
        self.assertFalse(cm.exception.code, f'Unexpected faults: {audit_r2.faults}')
        text = out_pass.getvalue()
        self.assertIn('PASS', text)
        self.assertIn('1 by their LFS pointer', text)
        self.assertIn('1 equal except for line ends', text)
        self.assertTrue(any('Locked by the owner' in msg for _, msg in audit_r2.notes))

    def test_fault_detection_for_resident_and_hero_limits(self):
        layout = self.shared_layout
        self._patch_core_paths(layout)
        sums = layout['r_hashes']

        # Break resident report in multiple independent ways (read-only against shared layout)
        rep = json.loads(json.dumps(layout['r_report']))
        rep['passed'] = False
        rep['faults'] = ['bad pose']
        rep['limits'][audit_r2.BLINK] = {'ok': True, 'value': 2.0, 'limit': 4.0}
        rep['limits'][audit_r2.HEIGHT] = {'ok': False, 'detail': 'too tall'}
        rep['limits'].pop(audit_r2.CARRIED)
        rep['limits']['FBX Body: normals can be compared'] = {'ok': False, 'value': False}
        rep['limits']['gear: pieces in the air'] = {'ok': False, 'value': 'bad', 'limit': 0.0}
        rep['native']['sole_error_mm'] = [0.25]
        rep['native']['opposite_leg'] = 0.05
        rep['native']['poses'].pop('crouch')
        rep['native']['poses']['walk']['stretched_percent'] = 0.8
        rep['native']['twists_without_skin'] = ['lowerarm_twist_01_l']
        rep['native']['gear']['comes_apart'] = 'unreadable'
        del rep['native']['gear']['in_the_air']
        rep['levels']['LOD1']['triangles'] = 15
        del rep['levels']['LOD1']['outline_mm']
        rep['levels']['LOD2']['outline_mm'] = 12.0
        rep['sha256'].pop(f'FBX/{layout["r_paths"]["FBX"].name}')
        rep['sha256'][f'LOD1/{layout["r_paths"]["LOD1"].name}'] = '0' * 64
        doc, _ = audit_r2.check_gltf.load(layout['r_paths']['GLB'])
        audit_r2.numbers(layout['r_who'], rep, doc, layout['r_paths'], sums)

        msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('says FAIL' in m for m in msgs))
        self.assertTrue(any('was not measured' in m for m in msgs))
        self.assertTrue(any('changed after check.py' in m for m in msgs))
        self.assertTrue(any('poses not measured' in m for m in msgs))
        self.assertTrue(any('twist joints without weight' in m for m in msgs))
        self.assertTrue(any('outline_mm' in m for m in msgs))
        self.assertTrue(any('older check.py' in m for m in msgs))
        self.assertTrue(any('cannot read' in m for m in msgs))
        self.assertTrue(any(audit_r2.BLINK in m for _, m in audit_r2.notes))

        # Featured resident clip validation (missing act clip, missing mouth)
        self.reset_state()
        with mock.patch.object(core, 'settings', return_value={'clips': {'act': True}}):
            rep2 = json.loads(json.dumps(layout['r_report']))
            rep2['glb']['parts'].pop('Mouth')
            audit_r2.clips(self.p1, layout['r_who'], rep2, sums)
        clip_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('no acting clip' in m for m in clip_msgs))
        self.assertTrue(any('no face shapes or no modelled mouth' in m for m in clip_msgs))

        # Heroine with DRESS_EXEMPT=False and broken delivery values
        self.reset_state()
        h_rep = json.loads(json.dumps(layout['h_report']))
        h_rep['native']['sole_error_mm'] = [0.5]
        h_rep['native']['poses']['walk']['costume_percent'] = 1.5
        h_rep['native']['locked']['mesh']['faults'] = ['moved']
        h_rep['native']['locked']['mesh']['touching_costume'] = 2
        h_rep['native']['locked']['touching']['points'] = 0
        h_rep[f'FBX/{layout["h_who"]}.fbx']['bones'] = 70
        h_rep[f'FBX/{layout["h_who"]}.fbx']['parts'][f'{layout["h_who"]}_Body'] = 99
        h_rep[f'Clips/{layout["h_clip"].name}']['frames'] = 30
        h_doc, _ = audit_r2.check_gltf.load(layout['h_paths']['GLB'])
        with mock.patch.object(audit_r2, 'DRESS_EXEMPT', False):
            audit_r2.heroine(layout['h_who'], h_rep, h_doc, layout['h_paths'], sums)
        h_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('bind sole, mm' in m for m in h_msgs))
        self.assertTrue(any('locked costume in walk' in m for m in h_msgs))
        self.assertTrue(any('locked costume changed' in m for m in h_msgs))
        self.assertTrue(any('covered none' in m for m in h_msgs))
        self.assertTrue(any('has 70 joints' in m for m in h_msgs))
        self.assertTrue(any('no acting clip' in m for m in h_msgs))

    def test_joints_textures_blender_package_evidence_and_pinned_faults(self):
        # Lightweight isolated temp layout (only the minimal files needed for fault tests)
        mini = {
            'root': self.root,
            'pinned_art': self.root / 'ArtSource' / 'Characters' / 'Shuangjin',
            'pinned_stage': self.root / 'Staging' / 'Characters' / 'Shuangjin',
            'art': self.root / 'ArtSource' / 'Characters' / 'ShuangjinR2',
            'stage': self.root / 'Staging' / 'Characters' / 'ShuangjinR2',
        }
        for d in (mini['pinned_art'], mini['pinned_stage'], mini['art'], mini['stage']):
            d.mkdir(parents=True, exist_ok=True)
        self._patch_core_paths(mini)
        known = audit_r2.slots()
        r_who = core.stem(self.p1)

        # Joints: missing pinned GLB, then moved shared joint + non-aux helper (in-memory bad_doc)
        bad_doc, bad_buf = _build_glb_doc(
            joint_names=['j_00'] + [f'j_{k:02d}' for k in range(2, audit_r2.JOINTS)] + ['j_01_renamed'],
            extra_joints=['bad_helper'],
            material_names=['M_SJ2_UnknownSlot'],
            embedded_images={'T_Mismatch': _png_header_bytes(64, 64)},
        )
        audit_r2.joints(self.p1, r_who, bad_doc)
        self.assertTrue(any('Fetch it from LFS' in m for _, m in audit_r2.faults))

        self.reset_state()
        with mock.patch.object(core, 'ROOT', self.shared_layout['root']), \
             mock.patch.object(core, 'PINNED_STAGE', self.shared_layout['pinned_stage']):
            audit_r2.joints(self.p1, r_who, bad_doc)
        j_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('shared joints missing or moved' in m for m in j_msgs))
        self.assertTrue(any('without the name aux_' in m for m in j_msgs))

        # Unknown slot, embedded image mismatch, and undersized face/body texture
        self.reset_state()
        small_face = _write_file(mini['stage'] / 'Textures' / 'T_SJ2_TestNPC_Face_D.png', _png_header_bytes(1024, 1024))
        small_hero = _write_file(mini['stage'] / 'Textures' / 'T_HuaYan_Body_D.png', _png_header_bytes(1024, 512))
        audit_r2.sized(r_who, {small_face, small_hero})
        s_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('1024 x 512' in m for m in s_msgs))
        self.assertTrue(any('under the 2K' in m for m in s_msgs))
        self.assertTrue(any('under the 4K' in m for m in s_msgs))

        self.reset_state()
        audit_r2.textures(self.p1, r_who, bad_doc, bad_buf, known, {})
        t_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('not on the list in README.md' in m for m in t_msgs))
        self.assertTrue(any('holds another T_Mismatch than Staging' in m for m in t_msgs))

        # Blender checks & one_build majority check
        self.reset_state()
        audit_r2.blender(self.p1, 'r01', None)
        audit_r2.blender(self.p1, 'r02', {'built_with': 'dev', 'blender': 'dev', 'role': audit_r2.ROLE})
        audit_r2.blender(self.p1, 'r03', {'built_with': '5.2.5', 'blender': '5.2.4', 'role': 'workstation'})
        audit_r2.built.update({'a': '5.2.5', 'b': '5.2.5', 'c': '5.2.4'})
        audit_r2.one_build()
        b_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('needs made_with' in m for m in b_msgs))
        self.assertTrue(any('does not name the version' in m for m in b_msgs))
        self.assertTrue(any('measured in 5.2.4' in m for m in b_msgs))
        self.assertTrue(any('render station' in m for m in b_msgs))
        self.assertTrue(any('most residents in 5.2.5' in m for m in b_msgs))

        # Package checks: empty file, LFS pointer, bad PNG magic, stray file, CRLF, PII path, missing shared fold
        self.reset_state()
        p_hashes: dict[Path, str] = {}
        _write_file(mini['art'] / 'empty.txt', b'', p_hashes)
        _write_file(mini['stage'] / 'FBX' / 'stray.fbx', b'version https://git-lfs.github.com/spec/v1\n', p_hashes)
        _write_file(mini['stage'] / 'Textures' / 'corrupt.png', b'NOTAPNG12345', p_hashes)
        _write_file(mini['art'] / 'pii.json', '{"p": "C:\\\\Users\\\\alice\\\\x"}\r\n', p_hashes)
        audit_r2.package([self.p1, audit_r2.HERO], p_hashes)
        p_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('is empty' in m for m in p_msgs))
        self.assertTrue(any('is an LFS pointer' in m for m in p_msgs))
        self.assertTrue(any('is not a .png file' in m for m in p_msgs))
        self.assertTrue(any('belongs to nobody' in m for m in p_msgs))
        self.assertTrue(any('Windows line ends' in m for m in p_msgs))
        self.assertTrue(any('holds a personal path' in m for m in p_msgs))
        self.assertTrue(any('Textures/tiles.json is missing' in m for m in p_msgs))

        # Evidence faults & rows() on a JSON list
        self.reset_state()
        list_json = _write_file(mini['art'] / 'list_report.json', '[{"asset": "SK_SJ2_01_TestNPC", "ok": true}]')
        self.assertIn(r_who, audit_r2.rows(list_json.name))
        r_glb_p = mini['stage'] / 'GLB' / f'{r_who}.glb'
        shared_p1_glb = self.shared_layout['pinned_stage'] / 'GLB' / f'{self.p1.stem}.glb'
        _write_file(mini['art'] / 'khronos.json', '{"files": []}\n')
        _write_file(mini['art'] / 'hair.json', '{"residents": []}\n')
        _write_file(mini['art'] / 'head.json', json.dumps({'residents': [
            {'asset': r_who, 'sha256': 'abc', 'first_pass_sha256': audit_r2.digest(shared_p1_glb), 'faults': ['chin shifted 3 mm']},
        ]}) + '\n')
        _write_file(mini['art'] / 'retarget.json', '{"residents": []}\n')
        _write_file(mini['art'] / 'unreal.json', '{"residents": []}\n')
        _write_file(mini['art'] / 'poses.json', '{"residents": []}\n')
        with mock.patch.object(core, 'PINNED_STAGE', self.shared_layout['pinned_stage']):
            audit_r2.evidence([self.p1], {r_glb_p: 'abc'})
        e_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('Khronos' in m for m in e_msgs))
        self.assertTrue(any('hair root' in m for m in e_msgs))
        self.assertTrue(any('chin shifted 3 mm' in m for m in e_msgs))
        self.assertTrue(any('retarget.json' in m for m in e_msgs))
        self.assertTrue(any('Unreal import' in m for m in e_msgs))
        self.assertTrue(any('Unreal joint sample' in m for m in e_msgs))

        # person() catches invalid GLB header (line 478) AND incomplete check report (reusing shared GLB)
        self.reset_state()
        _write_file(r_glb_p, b'bad-glb-bytes')
        audit_r2.person(self.p1, known, {r_glb_p: 'bad'})
        self.assertTrue(any('GLB: Bad GLB header' in m for _, m in audit_r2.faults))

        self.reset_state()
        with mock.patch.object(core, 'ROOT', self.shared_layout['root']), \
             mock.patch.object(core, 'ART', self.shared_layout['root'] / 'tmp_art'), \
             mock.patch.object(core, 'STAGE', self.shared_layout['stage']), \
             mock.patch.object(core, 'PINNED_STAGE', self.shared_layout['pinned_stage']):
            expected_chk = core.ART / 'checks' / f'{r_who}.json'
            _write_file(expected_chk, '{"passed": true}')
            audit_r2.person(self.p1, known, {self.shared_layout['r_paths']['GLB']: 'x', expected_chk: 'y'})
        self.assertTrue(any('report is incomplete' in m for _, m in audit_r2.faults))

        # pinned() missing/mismatched manifest, compare() diff buckets, and main() invalid --ids
        self.reset_state()
        _write_file(mini['root'] / 'docs' / 'character-model-standard.md', 'no hash here')
        self.assertEqual(audit_r2.pinned(), '')
        _write_file(mini['pinned_art'] / 'files.sha256', '')
        _write_file(mini['root'] / 'docs' / 'character-model-standard.md', f'files.sha256) has SHA-256 `{"0" * 64}`')
        self.assertEqual(audit_r2.pinned(), '')

        out_fail = io.StringIO()
        with mock.patch.object(sys, 'argv', ['audit_r2.py', '--ids', '999']), contextlib.redirect_stdout(out_fail):
            with self.assertRaises(SystemExit) as cm:
                audit_r2.main()
        self.assertTrue(cm.exception.code)
        self.assertIn('nobody has these numbers', out_fail.getvalue())

        self.reset_state()
        f_a, f_b, f_c = self.root / 'a.txt', self.root / 'b.txt', self.root / 'c.txt'
        audit_r2.compare('manifest', {f_a: '1', f_b: '2'}, {f_b: '9', f_c: '3'})
        c_msgs = [m for _, m in audit_r2.faults]
        self.assertTrue(any('missing' in m for m in c_msgs))
        self.assertTrue(any('not in the manifest' in m for m in c_msgs))
        self.assertTrue(any('changed' in m for m in c_msgs))


# ---------------------------------------------------------------------------
# 2. assemble.py tests
# ---------------------------------------------------------------------------

class _ChunkedStream:
    """Small chunked binary stream to test boundary overlap in assemble.scan()."""

    def __init__(self, chunks: list[bytes]):
        self._chunks = iter(chunks)

    def read(self, _n: int = -1) -> bytes:
        return next(self._chunks, b'')


class TestAssemble(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self._orig_art = core.ART
        self._orig_stage = core.STAGE
        self.addCleanup(self._restore_core)

    def _restore_core(self):
        core.ART = self._orig_art
        core.STAGE = self._orig_stage

    def _make_resident_build(self, build_dir: Path, who: str | None = None, *, passed: bool = True, pii: bool = False) -> Path:
        who = who or core.stem(core.PEOPLE[0])
        art = build_dir / 'art'
        stage = build_dir / 'staging'
        key = who.split('_', 3)[-1]
        hashes: dict[Path, str] = {}
        files = {
            f'rig/{who}.blend': _write_file(art / 'rig' / f'{who}.blend', b'BLENDER-test', hashes),
            f'GLB/{who}.glb': _write_file(stage / 'GLB' / f'{who}.glb', b'glTF-body' + ((b' C:' + b'\\Users\\' + b'secretuser\\x') if pii else b''), hashes),
            f'FBX/{who}.fbx': _write_file(stage / 'FBX' / f'{who}.fbx', b'FBX-body', hashes),
            f'LOD1/{who}.fbx': _write_file(stage / 'LOD1' / f'{who}.fbx', b'LOD1-body', hashes),
            f'LOD2/{who}.fbx': _write_file(stage / 'LOD2' / f'{who}.fbx', b'LOD2-body', hashes),
            f'Clips/A_{who}_Idle.fbx': _write_file(stage / 'Clips' / f'A_{who}_Idle.fbx', b'CLIP-idle', hashes),
        }
        _write_file(stage / 'Textures' / 'tiles.json', '{"Drape": 0.72}\n')
        _write_file(stage / 'Textures' / key / f'T_SJ2_{key}_D.png', _png_header_bytes(16, 16))
        _write_file(stage / 'Textures' / 'OtherPerson' / 'ignore.png', _png_header_bytes(16, 16))
        report = {
            'passed': passed,
            'faults': [] if passed else ['stretch too high'],
            'sha256': {k: hashes[p] for k, p in files.items()},
            'clip_files': {'Idle': {}},
        }
        return _write_file(art / 'checks' / f'{who}.json', json.dumps(report))

    def _make_hero_build(self, build_dir: Path) -> Path:
        who = assemble.HERO
        stage = build_dir / 'stage'
        hashes: dict[Path, str] = {}
        files = {
            f'rig/{who}.blend': _write_file(stage / 'rig' / f'{who}.blend', b'BLENDER-hero', hashes),
            f'GLB/{who}.glb': _write_file(stage / 'GLB' / f'{who}.glb', b'glTF-hero', hashes),
            f'FBX/{who}.fbx': _write_file(stage / 'FBX' / f'{who}.fbx', b'FBX-hero', hashes),
            f'LOD1/{who}.fbx': _write_file(stage / 'LOD1' / f'{who}.fbx', b'LOD1-hero', hashes),
            f'LOD2/{who}.fbx': _write_file(stage / 'LOD2' / f'{who}.fbx', b'LOD2-hero', hashes),
            f'Clips/A_{who}_Act.fbx': _write_file(stage / 'Clips' / f'A_{who}_Act.fbx', b'CLIP-act', hashes),
        }
        _write_file(stage / 'Textures' / 'tiles.json', '{"Drape": 0.72}\n')
        report = {k: {'sha256': hashes[p]} for k, p in files.items()}
        return _write_file(build_dir / 'delivery.json', json.dumps(report))

    def test_scan_private_and_search_blend(self):
        with mock.patch.dict(os.environ, {'USERNAME': 'bob', 'COMPUTERNAME': 'WORKSTATION99', 'USER': '', 'HOSTNAME': ''}, clear=False):
            want, words = assemble.private(['ab', 'short', 'longhostname'])
        # Short name 'ab' ignored; 'short' (len 5) matched only as folder, 'longhostname' (>7) matched standalone
        self.assertNotIn('ab', words)
        self.assertEqual(assemble.scan(io.BytesIO(b'plain short text'), want, words), [])
        self.assertTrue(assemble.scan(io.BytesIO(b'path /short/file'), want, words))
        self.assertTrue(assemble.scan(io.BytesIO(b'embedded longhostname here'), want, words))
        # Chunk boundary overlap catches split personal path
        split_hit = assemble.scan(_ChunkedStream([b'prefix C:\\Use', b'rs\\alice\\docs']), want, words)
        self.assertEqual(len(split_hit), 1)
        self.assertIn('Users\\\\alice', split_hit[0])

        # search() on non-.blend file directly exercises direct stream scan
        plain_file = _write_file(self.root / 'plain.txt', b'clean path /short/file inside')
        self.assertTrue(assemble.search(plain_file, want, words))

        # search() on .blend: missing Blender Python, success subprocess, failing subprocess
        blend = _write_file(self.root / 'char.blend', b'BLENDER-fake')
        fake_blender = self.root / 'blender_dir' / 'blender.exe'
        with mock.patch.object(slot, 'BLENDER', fake_blender):
            res_missing = assemble.search(blend, want, words)
            self.assertIn('no Python beside Blender', res_missing[0])
            fake_py = _write_file(self.root / 'blender_dir' / '5.2' / 'python' / 'bin' / 'python.exe', b'')
            with mock.patch.object(assemble.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout='["hit"]', stderr='')) as m_run:
                self.assertEqual(assemble.search(blend, want, words), ['hit'])
                self.assertEqual(m_run.call_args[0][0][0], fake_py)
            with mock.patch.object(assemble.subprocess, 'run', return_value=SimpleNamespace(returncode=1, stdout='', stderr='zstd failed')):
                self.assertIn('zstd failed', assemble.search(blend, want, words)[0])

    def test_collect_compare_copy_and_main_flows(self):
        p0_who = core.stem(core.PEOPLE[0])
        b1 = self.root / 'build1'
        b2 = self.root / 'build2'
        b_empty = self.root / 'empty_build'
        b_empty.mkdir()
        self._make_resident_build(b1, p0_who)
        self._make_hero_build(b2)
        dest_art, dest_stage = self.root / 'out_art', self.root / 'out_stage'

        # Clean --dry run writes nothing and returns 0
        with mock.patch.object(assemble, 'search', return_value=[]):
            buf = io.StringIO()
            with mock.patch.object(sys, 'argv', ['assemble.py', str(b1), str(b2), '--art', str(dest_art), '--stage', str(dest_stage), '--dry']), contextlib.redirect_stdout(buf):
                rc = assemble.main()
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertFalse(dest_art.exists())
        self.assertIn('2 people', buf.getvalue())
        self.assertIn('Not in these builds:', buf.getvalue())

        # Clean real copy writes all files and returns 0
        with mock.patch.object(assemble, 'search', return_value=[]):
            buf = io.StringIO()
            with mock.patch.object(sys, 'argv', ['assemble.py', str(b1), str(b2), '--art', str(dest_art), '--stage', str(dest_stage)]), contextlib.redirect_stdout(buf):
                rc = assemble.main()
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertTrue((dest_art / 'rig' / f'{p0_who}.blend').is_file())
        self.assertTrue((dest_art / 'checks' / f'{assemble.HERO}.json').is_file())
        self.assertFalse((dest_stage / 'Textures' / 'OtherPerson').exists())

        # Existing destination file differs -> fails without --replace, succeeds with --replace
        _write_file(dest_stage / 'GLB' / f'{p0_who}.glb', b'modified-on-dest')
        with mock.patch.object(assemble, 'search', return_value=[]):
            buf = io.StringIO()
            with mock.patch.object(sys, 'argv', ['assemble.py', str(b1), '--art', str(dest_art), '--stage', str(dest_stage)]), contextlib.redirect_stdout(buf):
                self.assertEqual(assemble.main(), 1)
            self.assertIn('Use --replace', buf.getvalue())
            with mock.patch.object(sys, 'argv', ['assemble.py', str(b1), '--art', str(dest_art), '--stage', str(dest_stage), '--replace']), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(assemble.main(), 0)

        # Fault coverage: empty build, duplicate person, unknown cast stem, missing file, unmeasured, hash mismatch, shared mismatch, PII
        b3 = self.root / 'build3'
        self._make_resident_build(b3, p0_who, passed=False, pii=True)
        b4 = self.root / 'build4'
        self._make_resident_build(b4, 'SK_SJ2_99_Unknown')
        (b4 / 'staging' / 'LOD2' / 'SK_SJ2_99_Unknown.fbx').unlink()
        rep4 = json.loads((b4 / 'art' / 'checks' / 'SK_SJ2_99_Unknown.json').read_text(encoding='utf-8'))
        del rep4['sha256']['LOD1/SK_SJ2_99_Unknown.fbx']
        _write_file(b4 / 'art' / 'checks' / 'SK_SJ2_99_Unknown.json', json.dumps(rep4))
        _write_file(b2 / 'stage' / 'Textures' / 'tiles.json', '{"Drape": 0.99}\n')
        _write_file(b1 / 'staging' / 'FBX' / f'{p0_who}.fbx', b'tampered-after-check')

        core.ART, core.STAGE = dest_art, dest_stage
        places, measured, faults, _ = assemble.collect([b_empty, b1, b2, b3, b4])
        f_msgs = [m for _, m in faults]
        self.assertTrue(any('holds no report' in m for m in f_msgs))
        self.assertTrue(any('in two builds' in m for m in f_msgs))
        self.assertTrue(any('not in the cast' in m for m in f_msgs))
        self.assertTrue(any('is missing' in m for m in f_msgs))
        self.assertTrue(any('was not measured' in m for m in f_msgs))

        every = sorted({f for some in places.values() for _, f in some})
        sums = {f: assemble.digest(f) for f in every}
        held = {s: ["'C:\\\\Users\\\\x'"] if s == sums[b1 / 'staging' / 'GLB' / f'{p0_who}.glb'] else [] for s in set(sums.values())}
        cmp_faults = assemble.compare(places, measured, sums, {}, held, replace=False)
        c_msgs = [m for _, m in cmp_faults]
        self.assertTrue(any('differs:' in m for m in c_msgs))
        self.assertTrue(any('not the file that was measured' in m for m in c_msgs))
        self.assertTrue(any('holds ' in m for m in c_msgs))

        # copy() detects post-copy digest mismatch
        src = _write_file(self.root / 'src.bin', b'abc')
        dst = self.root / 'dst.bin'
        with mock.patch.object(assemble, 'digest', return_value='deadbeef'):
            self.assertEqual(assemble.copy({dst: src}, {src: _sha256_bytes(b'abc')}), ['dst.bin'])


# ---------------------------------------------------------------------------
# 3. bake.py tests
# ---------------------------------------------------------------------------

class TestBake(unittest.TestCase):
    def test_polite_one_and_main(self):
        fake_k32 = SimpleNamespace(SetPriorityClass=mock.MagicMock())
        with mock.patch.object(bake.ctypes, 'windll', SimpleNamespace(kernel32=fake_k32)):
            bake.polite()
        fake_k32.SetPriorityClass.assert_called_once()
        self.assertEqual(fake_k32.SetPriorityClass.call_args[0][1], 0x4000)

        p1 = SimpleNamespace(i=1, key='Ferryman')
        called = []
        fake_mods = {s: SimpleNamespace(bake=lambda p, name=s: called.append((name, p.key))) for s in bake.STEPS}

        with mock.patch.object(core, 'person', return_value=p1), \
             mock.patch.object(core, 'seed_maps') as m_seed, \
             mock.patch.object(core, 'owns', side_effect=lambda name: name != 'hair_maps'), \
             mock.patch.object(bake.importlib, 'import_module', side_effect=lambda name: fake_mods[name]):
            msg_all = bake.one((1, None))
            self.assertIn('face_maps, surface_maps', msg_all)
            self.assertEqual(called, [('face_maps', 'Ferryman'), ('surface_maps', 'Ferryman')])
            m_seed.assert_called_once_with(p1, force=True)

            called.clear()
            msg_only = bake.one((1, ['surface_maps']))
            self.assertIn('surface_maps', msg_only)
            self.assertEqual(called, [('surface_maps', 'Ferryman')])

            called.clear()
            msg_none = bake.one((1, ['hair_maps']))
            self.assertIn('pinned maps only', msg_none)
            self.assertEqual(called, [])

        # main() caps workers to len(jobs) and uses polite initializer
        buf = io.StringIO()
        with mock.patch.object(bake, 'ProcessPoolExecutor', _SyncPool), \
             mock.patch.object(bake, 'one', side_effect=lambda j: f'ran {j[0]} {j[1]}'), \
             mock.patch.object(sys, 'argv', ['bake.py', '--ids', '2', '5', '--only', 'face_maps', '--workers', '8']), \
             contextlib.redirect_stdout(buf):
            bake.main()
        self.assertEqual(_SyncPool.last_init['max_workers'], 2)
        self.assertIs(_SyncPool.last_init['initializer'], bake.polite)
        self.assertIn('ran 2', buf.getvalue())
        self.assertIn('ran 5', buf.getvalue())


# ---------------------------------------------------------------------------
# 4. check_seen.py tests
# ---------------------------------------------------------------------------

def _quad_mesh(x0: float, x1: float, y: float, z0: float, z1: float, *, flip: bool = False, nx: int = 4, nz: int = 4):
    """Build a triangulated vertical sheet facing -Y (or +Y when flip=True)."""
    xs = np.linspace(x0, x1, nx + 1)
    zs = np.linspace(z0, z1, nz + 1)
    gx, gz = np.meshgrid(xs, zs, indexing='ij')
    v = np.stack([gx.ravel(), np.full(gx.size, y), gz.ravel()], axis=1)
    tris = []
    for ix in range(nx):
        for iz in range(nz):
            a = ix * (nz + 1) + iz
            b = (ix + 1) * (nz + 1) + iz
            c = b + 1
            d = a + 1
            if flip:
                tris.extend([(a, c, b), (a, d, c)])
            else:
                tris.extend([(a, b, c), (a, c, d)])
    return v, np.array(tris, dtype='i')


def _make_seen_npz(path: Path, person_id: int = 1, *, leg_through: bool = True, include_cover: bool = True) -> Path:
    """Build a synthetic figure NPZ with legs, waist, front/back skirt, sash, sash end, and trouser."""
    parts_v, parts_tri, parts_piece, parts_low = [], [], [], []
    names = ['Body', 'Skirt front', 'Skirt back', 'Waist sash', 'Sash tail', 'Trouser leg_l', 'Tiny patch', 'Upper vest', 'Tiny vest']

    def add(v, tri, piece_idx, is_low):
        off = sum(len(a) for a in parts_v)
        parts_v.append(v)
        parts_tri.append(tri + off)
        parts_piece.append(np.full(len(tri), piece_idx, dtype='i2'))
        parts_low.append(np.full(len(tri), is_low, dtype=bool))

    # Body: floor anchor + upper torso (above sash) + leg patch at y=-0.106 (pokes 6mm in front of front skirt at y=-0.10)
    # and a lower shin under the back skirt at y=+0.094 (in front of inner face of back skirt at y=+0.10)
    v_chest, t_chest = _quad_mesh(-0.15, 0.15, -0.02, 0.70, 1.65, flip=False, nx=2, nz=2)
    add(v_chest, t_chest, 0, True)
    v_floor, t_floor = _quad_mesh(-0.08, 0.08, 0.0, 0.0, 0.10, flip=False, nx=1, nz=1)
    add(v_floor, t_floor, 0, True)
    # Chest bit poking in front of front skirt ABOVE the sash (z in [0.95, 1.05]) -> exercises above_mm2
    v_high_poke, t_high_poke = _quad_mesh(-0.04, 0.04, -0.105, 0.96, 1.06, flip=False, nx=1, nz=1)
    add(v_high_poke, t_high_poke, 0, True)
    # Leg poking slightly in front of front skirt BELOW the sash (z in [0.35, 0.55], gap = 6mm < SKIM)
    if leg_through:
        v_poke, t_poke = _quad_mesh(-0.05, 0.05, -0.106, 0.35, 0.55, flip=False, nx=2, nz=2)
        add(v_poke, t_poke, 0, True)
        # Connected deep poke (gap = 25mm, between SKIM and WHOLE) to exercise nd.label expansion
        v_deep, t_deep = _quad_mesh(-0.03, 0.03, -0.125, 0.40, 0.50, flip=False, nx=1, nz=1)
        add(v_deep, t_deep, 0, True)
    # Leg visible under hem (in front of back skirt inner side at y=+0.10)
    v_under, t_under = _quad_mesh(0.18, 0.28, 0.094, 0.30, 0.50, flip=False, nx=2, nz=2)
    add(v_under, t_under, 0, True)

    if include_cover:
        # Front skirt facing -Y (outward) covering x in [-0.20, 0.20], z in [0.15, 1.10]
        v_sf, t_sf = _quad_mesh(-0.20, 0.20, -0.10, 0.15, 1.10, flip=False, nx=3, nz=4)
        add(v_sf, t_sf, 1, False)
        # Back skirt facing +Y (outward -> camera at side 0 sees its INNER face!) covering x in [0.12, 0.36], z in [0.15, 0.65]
        v_sb, t_sb = _quad_mesh(0.12, 0.36, 0.10, 0.15, 0.65, flip=True, nx=3, nz=3)
        add(v_sb, t_sb, 2, False)
        # Waist sash around z in [0.88, 0.94]
        v_sash, t_sash = _quad_mesh(-0.22, 0.22, -0.11, 0.88, 0.94, flip=False, nx=2, nz=1)
        add(v_sash, t_sash, 3, False)
        # Sash tail (kind == 1) hanging below waist at x in [-0.32, -0.22]
        v_tail, t_tail = _quad_mesh(-0.32, -0.22, -0.10, 0.30, 0.80, flip=False, nx=2, nz=2)
        add(v_tail, t_tail, 4, False)
        # Trouser piece (LEFT_OUT, low=True)
        v_tr, t_tr = _quad_mesh(-0.04, 0.04, -0.05, 0.20, 0.60, flip=False, nx=1, nz=1)
        add(v_tr, t_tr, 5, True)
        # Tiny piece below waist (< SMALL = 0.01 m2) -> left out as 'smaller than 100 cm2'
        v_tiny, t_tiny = _quad_mesh(0.0, 0.04, -0.09, 0.20, 0.24, flip=False, nx=1, nz=1)
        add(v_tiny, t_tiny, 6, False)
        # Upper vest above waist (z > 0.55*1.65 = 0.9075) with area >= SMALL -> 'ends above the waist'
        v_vest, t_vest = _quad_mesh(-0.15, 0.15, -0.08, 1.05, 1.45, flip=False, nx=1, nz=1)
        add(v_vest, t_vest, 7, False)
        # Tiny piece above waist (< SMALL) -> reason None
        v_tvest, t_tvest = _quad_mesh(0.0, 0.04, -0.08, 1.10, 1.14, flip=False, nx=1, nz=1)
        add(v_tvest, t_tvest, 8, False)
    else:
        # Include a sash tail (kind == 1) and trouser (kind == 0) with zero kind == 2 covers
        v_tail, t_tail = _quad_mesh(-0.32, -0.22, -0.10, 0.30, 0.80, flip=False, nx=2, nz=2)
        add(v_tail, t_tail, 4, False)
        v_tr, t_tr = _quad_mesh(-0.04, 0.04, -0.05, 0.20, 0.60, flip=False, nx=1, nz=1)
        add(v_tr, t_tr, 5, True)

    v_all = np.vstack(parts_v).astype('f')
    tri_all = np.vstack(parts_tri).astype('i')
    piece_all = np.concatenate(parts_piece).astype('i2')
    low_all = np.concatenate(parts_low)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        i=person_id,
        tri=tri_all,
        piece=piece_all,
        names=np.array(names),
        low=low_all,
        at_stance=v_all,
        at_stride_l=v_all,
    )
    return path


class TestCheckSeen(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        check_seen.above.cache_clear()
        check_seen.outward.cache_clear()
        self.addCleanup(check_seen.above.cache_clear)
        self.addCleanup(check_seen.outward.cache_clear)

    def _setup_cast(self, i: int = 1, garments: list | None = None, seen_entries: list | None = None):
        cast_dir = self.root / 'cast' / f'{i:02d}'
        cast_dir.mkdir(parents=True, exist_ok=True)
        if garments is None:
            garments = [
                {'kind': 'coat', 'panels': [[0, 0, 0, 'Skirt front']]},
                {'kind': 'shell', 'name': 'Skirt back'},
                {'kind': 'sash', 'name': 'Waist sash'},
            ]
        _write_file(cast_dir / 'costume.json', json.dumps({'garments': garments}))
        if seen_entries is not None:
            _write_file(cast_dir / 'seen.json', json.dumps(seen_entries))

    def test_write_declared_near_view_judge_and_covers_errors(self):
        # Test write() with arm/clavicle/sewn/fray/trouser filtering
        joints = ['pelvis', 'clavicle_l', 'upperarm_l', 'thigh_l']
        body_v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype='d')
        body_tri = np.array([[0, 1, 2], [0, 1, 3], [1, 2, 3]], dtype='i')
        body_ids = np.array([[0, 0, 0, 0], [1, 0, 0, 0], [2, 0, 0, 0], [3, 0, 0, 0]], dtype='i')
        body_w = np.array([[1, 0, 0, 0], [1, 0, 0, 0], [1, 0, 0, 0], [1, 0, 0, 0]], dtype='d')
        body = rig_skin.Part('Body', None, body_v, body_tri, body_ids, body_w)

        cloth_v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1], [1, 0, 1]], dtype='d')
        cloth_tri = np.array([[0, 1, 2], [3, 4, 5]], dtype='i')
        cloth_ids = np.zeros((6, 4), dtype='i')
        cloth_w = np.tile(np.array([1.0, 0, 0, 0]), (6, 1))
        cloth = rig_skin.Part(
            'Garments', None, cloth_v, cloth_tri, cloth_ids, cloth_w,
            notes={
                'names': np.array(['Trouser leg_l'] * 3 + ['Hem fray'] * 3),
                'kinds': np.array(['cloth'] * 3 + ['fray'] * 3),
            },
        )
        out_npz = self.root / 'written.npz'
        poses = {'stance': np.tile(np.eye(4), (4, 1, 1))}
        check_seen.write(out_npz, 1, joints, body, cloth, poses, sewn=np.array([False, True, False]))
        d = np.load(out_npz)
        # Body tri 0 uses vert 2 (upperarm_l -> arm=True -> low=False), tri 1 is sewn -> low=False, tri 2 uses vert 2 -> arm=True
        # Cloth tri 1 is fray (dropped), cloth tri 0 is Trouser -> low=True!
        self.assertEqual(d['low'].tolist(), [False, False, False, True])
        self.assertIn('at_stance', d.files)

        # near_view wraparound
        self.assertTrue(check_seen.near_view(0, 0))
        self.assertTrue(check_seen.near_view(0, 45))
        self.assertTrue(check_seen.near_view(0, 315))
        self.assertFalse(check_seen.near_view(0, 90))
        self.assertFalse(check_seen.near_view(315, 45))

        # judge() decision priority
        self.assertEqual(check_seen.judge('Tail front left', 0.2, False, ['Tail front'], []), (2, None))
        self.assertEqual(check_seen.judge('Belt tassel', 0.2, False, [], []), (1, None))
        self.assertEqual(check_seen.judge('Collar trim', 0.05, True, [], []), (0, 'ends above the waist'))
        self.assertEqual(check_seen.judge('Tiny trim', 0.001, True, [], []), (0, None))
        self.assertEqual(check_seen.judge('Left sleeve', 0.2, False, [], []), (0, 'belongs to an arm'))
        self.assertEqual(check_seen.judge('Tiny piece', 0.002, False, [], []), (0, 'smaller than 100 cm2'))
        self.assertEqual(check_seen.judge('Pleated panel', 0.2, False, [], []), (2, None))

        # declared() validation
        with mock.patch.object(check_seen, 'HERE', self.root):
            self._setup_cast(1, seen_entries=None)
            self.assertEqual(check_seen.declared(1), [])
            self._setup_cast(1, seen_entries=[{
                'pose': 'stance', 'view_degrees': 0, 'piece': 'Body',
                'through': 'Skirt front', 'limit_mm2': 0, 'why': 'ok',
            }])
            dec = check_seen.declared(1)
            self.assertEqual(dec[0]['piece'], ['Body'])
            self.assertEqual(dec[0]['through'], ['Skirt front'])
            # Bad pose / view / extra key raises SystemExit
            self._setup_cast(1, seen_entries=[{
                'pose': 'badpose', 'view_degrees': 12, 'piece': ['Body'],
                'through': ['Skirt front'], 'limit_mm2': 10, 'why': 'x', 'extra': 1,
            }])
            with self.assertRaises(SystemExit):
                check_seen.declared(1)

            # covers() raises when costume.json names a missing garment
            self._setup_cast(1, garments=[{'kind': 'shell', 'name': 'Missing cloak'}])
            npz_path = _make_seen_npz(self.root / 'missing_garment.npz', 1)
            with self.assertRaises(SystemExit) as cm:
                check_seen.covers(1, np.load(npz_path))
            self.assertIn('Missing cloak', str(cm.exception))

    def test_measure_look_pictures_declared_and_main(self):
        art_dir = self.root / 'art'
        pic_dir = self.root / 'pics'
        seen_npz = _make_seen_npz(art_dir / 'seen' / 'SK_SJ2_01_Test.npz', 1, leg_through=True)

        # Configure declared entries: one unused, one under-limit (or over-limit)
        with mock.patch.object(check_seen, 'HERE', self.root), \
             mock.patch.object(check_seen, 'PIXEL', 0.015), \
             mock.patch.object(check_seen, 'EDGE', 1), \
             mock.patch.object(check_seen, 'SIDES', (0, 180)), \
             mock.patch.object(check_seen, 'ProcessPoolExecutor', _SyncPool):

            # 1. Even a generous annotation cannot waive the full visible area.
            self._setup_cast(1, seen_entries=[
                {'pose': 'stance', 'view_degrees': 0, 'piece': ['Body'], 'through': ['Skirt front'], 'limit_mm2': 50000, 'why': 'accepted'},
                {'pose': 'step_4', 'view_degrees': 180, 'piece': ['Body'], 'through': ['Skirt front'], 'limit_mm2': 100, 'why': 'old'},
            ])
            buf = io.StringIO()
            with mock.patch.object(sys, 'argv', ['check_seen.py', str(art_dir), '--pictures', str(pic_dir)]), contextlib.redirect_stdout(buf):
                with self.assertRaises(SystemExit) as cm:
                    check_seen.main()
            self.assertTrue(cm.exception.code)
            report = json.loads((art_dir / 'seen.json').read_text(encoding='utf-8'))
            row = report['residents'][0]
            self.assertFalse(row['passed'])
            self.assertGreater(row['stance_walk']['mm2'], check_seen.LIMIT)
            self.assertEqual(row['stance_walk']['counts_mm2'], 0)
            self.assertGreater(row['stance_walk']['under_hem_mm2'], 0)
            self.assertGreater(row['above_waist_mm2']['mm2'], 0)
            self.assertEqual(row['declared'][0]['over_its_limit'], False)
            self.assertEqual(row['declared'][1]['note'], 'nothing there any more')
            self.assertTrue(list(pic_dir.glob('*.png')))

            # 2. Failing run where declared entry is over its own limit -> counts and exits 1
            self._setup_cast(1, seen_entries=[
                {'pose': 'stance', 'view_degrees': 0, 'piece': ['Body'], 'through': ['Skirt front'], 'limit_mm2': 10, 'why': 'too small'},
            ])
            buf_fail = io.StringIO()
            with mock.patch.object(sys, 'argv', ['check_seen.py', str(art_dir)]), contextlib.redirect_stdout(buf_fail):
                with self.assertRaises(SystemExit) as cm:
                    check_seen.main()
            self.assertTrue(cm.exception.code)
            self.assertIn('OVER ITS LIMIT', buf_fail.getvalue())

            # 3. No covering garments raises NO DATA SystemExit
            self._setup_cast(2, garments=[])
            no_cov = _make_seen_npz(self.root / 'nocov.npz', 2, leg_through=False, include_cover=False)
            # Also test belt() fallback without sash
            with np.load(no_cov) as d_nc:
                b_z = check_seen.belt(2, d_nc, d_nc['at_stance'])
                expected_bz = float(d_nc['at_stance'][:, 2].min() + check_seen.WAIST * (d_nc['at_stance'][:, 2].max() - d_nc['at_stance'][:, 2].min()))
            self.assertAlmostEqual(b_z, expected_bz, places=5)
            with self.assertRaises(SystemExit) as cm:
                check_seen.measure(no_cov)
            self.assertIn('nothing on this figure covers', str(cm.exception))

            # 4. Empty seen/ folder raises NO DATA
            empty_art = self.root / 'empty_art'
            (empty_art / 'seen').mkdir(parents=True)
            with mock.patch.object(sys, 'argv', ['check_seen.py', str(empty_art)]):
                with self.assertRaises(SystemExit) as cm:
                    check_seen.main()
            self.assertIn('holds no figure', str(cm.exception))

            # 5. through() with empty cover mask returns empty bool arrays
            z_ids = np.full((8, 8), -1)
            z_deep = np.full((8, 8), 1e9)
            s, u, nr = check_seen.through(
                np.zeros(2, bool), np.zeros(2, bool), z_ids, z_deep,
                np.zeros((2, 3), int), np.zeros(2, int), np.zeros((3, 3)), np.ones(2, bool),
            )
            self.assertFalse(s.any())
            self.assertFalse(u.any())
            self.assertEqual(nr.sum(), 0)


# ---------------------------------------------------------------------------
# 5. rig_retarget.py tests
# ---------------------------------------------------------------------------

def _make_fake_arm(hand_r_z: float = 0.85):
    """Build a minimal synthetic armature compatible with pose_rig.Rig.of()."""
    specs = [
        ('root', None, (0.0, 0.0, 0.0)),
        ('pelvis', 'root', (0.0, 0.0, 0.95)),
        ('clavicle_l', 'pelvis', (0.05, 0.0, 1.40)),
        ('upperarm_l', 'clavicle_l', (0.18, 0.0, 1.40)),
        ('lowerarm_l', 'upperarm_l', (0.45, 0.0, 1.40)),
        ('hand_l', 'lowerarm_l', (0.70, 0.0, 1.40)),
        ('clavicle_r', 'pelvis', (-0.05, 0.0, 1.40)),
        ('upperarm_r', 'clavicle_r', (-0.18, 0.0, 1.40)),
        ('lowerarm_r', 'upperarm_r', (-0.45, 0.0, 1.40)),
        ('hand_r', 'lowerarm_r', (-0.70, 0.0, hand_r_z)),
        ('foot_l', 'pelvis', (0.10, 0.0, 0.08)),
        ('foot_r', 'pelvis', (-0.10, 0.0, 0.08)),
    ]
    by_name = {}
    bones = []
    for name, parent_name, head in specs:
        mat = np.eye(4)
        mat[:3, 3] = head
        bone = SimpleNamespace(name=name, parent=by_name.get(parent_name), matrix_local=mat)
        by_name[name] = bone
        bones.append(bone)
    return SimpleNamespace(data=SimpleNamespace(bones=bones), get=lambda k, d='': '{}' if k == 'follow' else d)


class TestRigRetarget(unittest.TestCase):
    def test_matrix_quaternion_roundtrip_and_identity(self):
        np.testing.assert_allclose(rig_retarget.matrix([1.0, 0.0, 0.0, 0.0]), np.eye(3), atol=1e-12)
        # +90 deg about Z: x -> +y, y -> -x
        q_z90 = [np.cos(np.pi / 4), 0.0, 0.0, np.sin(np.pi / 4)]
        r = rig_retarget.matrix(np.array(q_z90) * 3.0)  # unnormalized input
        expected = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        np.testing.assert_allclose(r, expected, atol=1e-12)
        np.testing.assert_allclose(pose_rig.quaternion(r), q_z90, atol=1e-12)

    def test_solve_pass_fail_and_convention(self):
        # Symmetric arms: drop left arm -45 deg around Y (rotates +X toward -Z), right arm +45 deg around Y (-X toward -Z)
        arm = _make_fake_arm(hand_r_z=1.40)
        p = SimpleNamespace(i=1, key='Ferryman')
        ctx = SimpleNamespace(arm=arm, p=p)
        v = np.array([[0.18, 0.0, 1.40], [0.30, 0.0, 1.40], [0.18, 0.05, 1.40]], dtype='d')
        tri = np.array([[0, 1, 2]], dtype='i')
        ids = np.array([[3, 0, 0, 0]] * 3, dtype='i')  # all rigidly bound to upperarm_l -> 0% stretch
        w = np.tile(np.array([1.0, 0.0, 0.0, 0.0]), (3, 1))
        part = rig_skin.Part('Body', None, v, tri, ids, w)

        rot_l = pose_rig.turn((0.0, 1.0, 0.0), 45.0)   # +X -> (cos45, 0, -sin45)
        rot_r = pose_rig.turn((0.0, 1.0, 0.0), -45.0)  # -X -> (-cos45, 0, -sin45)
        fake_retarget = SimpleNamespace(
            CONVENTION={'order': 'Quaternions are [w, x, y, z].'},
            targets=lambda _arm: ({'upperarm_l': rot_l, 'upperarm_r': rot_r}, {'l': 45.0, 'r': 45.0}),
        )

        with mock.patch.object(core, 'first_pass', return_value=fake_retarget), \
             mock.patch.object(rig_skin, 'gather', return_value=[part]):
            self.assertEqual(rig_retarget.convention(), fake_retarget.CONVENTION)
            res = rig_retarget.solve(ctx)

        self.assertEqual(res['asset'], 'SK_SJ2_01_Ferryman')
        self.assertEqual(res['arm_drop_degrees'], {'l': 45.0, 'r': 45.0})
        self.assertTrue(res['check']['passed'])
        self.assertAlmostEqual(res['check']['wrist_difference_mm'], 0.0, places=2)
        self.assertEqual(res['check']['stretched_percent'], 0.0)
        # Opposite Y-axis rotation signs on left vs right upperarm; local matches delta when rest=I
        dl = res['bones']['upperarm_l']['delta']
        dr = res['bones']['upperarm_r']['delta']
        self.assertGreater(dl[2], 0.3)
        self.assertLess(dr[2], -0.3)
        np.testing.assert_allclose(res['bones']['upperarm_l']['local'], dl, atol=1e-6)
        np.testing.assert_allclose(rig_retarget.matrix(dl), rot_l, atol=1e-5)

        # Asymmetric wrist heights -> fails WRISTS threshold (5mm)
        arm_asym = _make_fake_arm(hand_r_z=1.35)
        ctx_asym = SimpleNamespace(arm=arm_asym, p=p)
        with mock.patch.object(core, 'first_pass', return_value=fake_retarget):
            res_asym = rig_retarget.solve(ctx_asym, parts=[part])
        self.assertFalse(res_asym['check']['passed'])
        self.assertGreater(res_asym['check']['wrist_difference_mm'], rig_retarget.WRISTS)

        # Excessive mesh stretch (> SMEAR = 0.2%) fails check even with level wrists
        v_stretch = np.array([[0.30, 0.0, 1.40], [0.31, 0.0, 1.40], [0.30, 0.01, 1.40]], dtype='d')
        ids_stretch = np.array([[1, 0, 0, 0], [3, 0, 0, 0], [1, 0, 0, 0]], dtype='i')  # spans pelvis & rotated upperarm_l
        part_stretch = rig_skin.Part('Body', None, v_stretch, tri, ids_stretch, w)
        with mock.patch.object(core, 'first_pass', return_value=fake_retarget):
            res_str = rig_retarget.solve(ctx, parts=[part_stretch])
        self.assertEqual(res_str['check']['wrist_difference_mm'], 0.0)
        self.assertGreater(res_str['check']['stretched_percent'], rig_retarget.SMEAR)
        self.assertFalse(res_str['check']['passed'])


# ---------------------------------------------------------------------------
# 6. hair_keys.py tests
# ---------------------------------------------------------------------------

class TestHairKeys(unittest.TestCase):
    def test_valid_spec_and_every_unknown_key_error(self):
        valid = {
            'dye': '#1a1614',
            'grey': 0.1,
            'bare': [{'side': 'front', 'poly': [[0, 0], [10, 0], [10, 10]], 'depth': [-10, 10]}],
            'mend': [{'ball': [0, 10, 20, 15], 'all': True}],
            'masses': [{
                'name': 'crown',
                'take': [{'side': 'top', 'poly': [[0, 0], [5, 5]]}],
                'gate': {'light': 180, 'dark': 10, 'chroma': 40},
                'strokes': [{'line': [[0, 0, 0], [0, 10, 10]], 'reach': 16, 'pull': 3}],
                'layers': [{'kind': 'base', 'count': 40, 'width': [5, 9], 'bow': [0, 2]}],
                'hairline': [{'count': 12, 'length': [8, 14], 'where': [{'ball': [0, 0, 0, 5]}]}],
            }],
            'lumps': [{'name': 'bump', 'take': [{'ball': [1, 2, 3, 4]}], 'keep': 0}],
            'sheets': [{
                'name': 'fringe',
                'guides': [[[0, 0, 0], [0, 5, -5]], [[5, 0, 0], [5, 5, -5]]],
                'layers': [{'kind': 'lock', 'count': 10, 'start': [0, 0.02], 'end': [0.8, 1.0]}],
            }],
            'brows': [{'line': [[10, 20, 4]], 'count': 15, 'lean': [70, 110]}],
        }
        hair_keys.check(valid)

        # Reject bad keys across every table level
        cases = [
            ({**valid, 'typo_root': 1}, 'hair.json: typo_root'),
            ({'masses': [{'bad_mass': 1}]}, 'masses.0: bad_mass'),
            ({'masses': [{'name': 'top', 'gate': {'nope': 1}}]}, 'masses.top.gate: nope'),
            ({'masses': [{'name': 'top', 'layers': [{'bad_layer': 1}]}]}, 'masses.top.layers[0]: bad_layer'),
            ({'masses': [{'name': 'top', 'hairline': [{'bad_hl': 1}]}]}, 'masses.top.hairline[0]: bad_hl'),
            ({'masses': [{'name': 'top', 'strokes': [{'bad_st': 1}]}]}, 'masses.top.strokes[0]: bad_st'),
            ({'sheets': [{'name': 's1', 'layers': [{'bow': [0, 1]}]}]}, 'sheets.s1.layers[0]: bow'),
            ({'lumps': [{'name': 'l1', 'goal': []}]}, 'lumps.l1: goal'),
            ({'brows': [{'bad_brow': 1}]}, 'brows.0: bad_brow'),
            ({'mend': [{'side': 'front', 'bad_out': 1}]}, 'hair.json.mend[0]: bad_out'),
        ]
        for spec, expected_msg in cases:
            with self.assertRaises(ValueError) as cm:
                hair_keys.check(spec)
            self.assertIn(expected_msg, str(cm.exception))

    def test_cli_reference_and_ids_mode(self):
        script = str(R2_DIR / 'hair_keys.py')
        out_ref = io.StringIO()
        with mock.patch.object(sys, 'argv', ['hair_keys.py']), contextlib.redirect_stdout(out_ref):
            runpy.run_path(script, run_name='__main__')
        self.assertIn('sheet layer', out_ref.getvalue())
        self.assertIn('hairline', out_ref.getvalue())

        out_ids = io.StringIO()
        with mock.patch.object(core, 'settings', return_value={'dye': '#222'}), \
             mock.patch.object(sys, 'argv', ['hair_keys.py', '--ids', '3']), \
             contextlib.redirect_stdout(out_ids):
            runpy.run_path(script, run_name='__main__')
        self.assertIn('03 settings are known', out_ids.getvalue())


# ---------------------------------------------------------------------------
# 7. hero_core.py tests
# ---------------------------------------------------------------------------

class TestHeroCore(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_stamp_dump_source_slots_locked_and_hair_faces(self):
        ease_p = self.root / 'ease.npz'
        dump_p = self.root / 'source.npz'
        part_p = self.root / 'hair_part.npz'

        with mock.patch.object(hc, 'HERE', self.root), \
             mock.patch.object(hc, 'EASE', ease_p), \
             mock.patch.object(hc, 'DUMP', dump_p), \
             mock.patch.object(hc, 'PART', part_p):
            # stamp() before and after ease.npz creation
            self.assertEqual(hc.stamp(True), 'pinned')
            ease_p.write_bytes(b'eased-weights-payload')
            expected_stamp = _sha256_bytes(b'eased-weights-payload')[:12]
            self.assertEqual(hc.stamp(True), expected_stamp)
            self.assertEqual(hc.stamp(False), 'pinned')

            # Synthetic 8-triangle hero mesh covering every slot/height/texel/hair combination:
            # 0: GOLD above LOW (locked=True)
            # 1: JEWELRY above LOW (locked=True)
            # 2: SKIN below LOW z=1.0 (locked=True)
            # 3: SKIN above LOW with 75% locked texels (locked=True)
            # 4: SKIN above LOW with 25% locked texels (locked=False)
            # 5: HAIR in hair_part even though z < LOW (locked=False because ~hair)
            # 6: extra body_slot==2 -> CARDS even though z < LOW (locked=False)
            # 7: extra body_slot==1 -> JEWELRY (locked=True)
            zs = [1.45, 1.45, 1.00, 1.40, 1.40, 1.10, 1.10, 1.45]
            verts, tris = [], []
            for idx, z in enumerate(zs):
                b = idx * 3
                verts.extend([[0.0, 0.0, z], [0.1, 0.0, z], [0.0, 0.1, z]])
                tris.append([b, b + 1, b + 2])
            d_dict = {
                'body_v': np.array(verts, dtype='d'),
                'body_tri': np.array(tris, dtype='i'),
                'body_slot': np.array([0, 0, 0, 0, 0, 0, 2, 1], dtype='i'),
                'old_slot': np.array([hc.GOLD, hc.JEWELRY, hc.SKIN, hc.SKIN, hc.SKIN, hc.HAIR], dtype='i'),
            }
            np.savez(dump_p, **d_dict)
            np.savez(part_p, hair=np.array([5], dtype='i'))
            np.savez(self.root / 'skin_texels.npz', key=np.array([10, 11, 12, 13, 20, 21, 22, 23]), triangle=np.array([3, 3, 3, 3, 4, 4, 4, 4]))
            np.savez(self.root / 'locked_texels.npz', key=np.array([10, 11, 12, 20]))

            loaded = hc.dump()
            slots = hc.source_slots(loaded)
            self.assertEqual(slots.tolist(), [hc.GOLD, hc.JEWELRY, hc.SKIN, hc.SKIN, hc.SKIN, hc.HAIR, hc.CARDS, hc.JEWELRY])
            lock = hc.locked(loaded)
            self.assertEqual(lock.tolist(), [True, True, True, True, False, False, False, True])

            # hair_faces() with source_slot attribute vs fallback to dump()
            attr_vals = np.array([hc.SKIN, hc.HAIR, hc.CARDS, hc.GOLD], dtype='i')
            fake_attr = SimpleNamespace(data=SimpleNamespace(foreach_get=lambda _k, dst: dst.__setitem__(slice(None), attr_vals)))
            body_with_attr = SimpleNamespace(data=SimpleNamespace(
                polygons=[None] * 4,
                attributes={'source_slot': fake_attr},
            ))
            self.assertEqual(hc.hair_faces(body_with_attr).tolist(), [False, True, True, False])

            body_fallback = SimpleNamespace(data=SimpleNamespace(polygons=[None] * 8, attributes={}))
            self.assertEqual(hc.hair_faces(body_fallback).tolist(), [False, False, False, False, False, True, True, False])

    def test_beside_neck_and_closest(self):
        pts = np.array([
            [0.07, 0.02, 1.35],   # fully inside -> 1.0
            [-0.07, 0.02, 1.35],  # symmetric on -X -> 1.0
            [0.07, 0.09, 1.35],   # behind -> 0.0
            [0.01, 0.02, 1.35],   # center throat -> 0.0
            [0.07, 0.02, 1.25],   # below shoulder -> 0.0
            [0.045, 0.055, 1.30], # exact smoothstep midpoint -> 0.5^3 = 0.125
        ])
        val = hc.beside_neck(pts)
        np.testing.assert_allclose(val, [1.0, 1.0, 0.0, 0.0, 0.0, 0.125], atol=1e-12)

        # closest(): interior projection, edge projection, vertex clamp, degenerate zero-area triangle
        tri = np.array([
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],  # right triangle in XY
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]],  # degenerate collinear
        ])
        np.testing.assert_allclose(hc.closest(np.array([0.25, 0.25, 0.5]), tri[:1]), [[0.25, 0.25, 0.0]], atol=1e-12)
        np.testing.assert_allclose(hc.closest(np.array([0.5, -0.4, 0.2]), tri[:1]), [[0.5, 0.0, 0.0]], atol=1e-12)
        np.testing.assert_allclose(hc.closest(np.array([-1.0, -1.0, 0.3]), tri[:1]), [[0.0, 0.0, 0.0]], atol=1e-12)
        np.testing.assert_allclose(hc.closest(np.array([1.2, 0.5, 0.0]), tri[1:]), [[1.2, 0.0, 0.0]], atol=1e-12)


# ---------------------------------------------------------------------------
# 8. hero_marks.py tests
# ---------------------------------------------------------------------------

class TestHeroMarks(unittest.TestCase):
    def _build_synthetic_head(self):
        """Construct a clean frontal face quad mesh covering hero_marks.EYES UVs + a degenerate UV tri."""
        # Map island_uv box covering x in [100, 950], y in [150, 320] affinely to chart (cx, cy, cz=20):
        # u = (3053.5 - y)/4096 -> increases as y decreases; v = (3291.5 - x)/4096 -> decreases as x increases
        # So cx = 128 + (515 - x_pix) * -0.15 => cx increases with x_pix; cy = 120 + (y_pix - 230) * 0.15
        u0, u1 = (3053.5 - 320.0) / 4096.0, (3053.5 - 150.0) / 4096.0
        v0, v1 = (3291.5 - 950.0) / 4096.0, (3291.5 - 100.0) / 4096.0
        uv_corners = np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]], dtype='d')

        def uv_to_chart(u, v):
            x_pix = 3291.5 - v * 4096.0
            y_pix = 3053.5 - u * 4096.0
            return np.stack([60.0 + (x_pix - 100.0) * 0.16, 80.0 + (y_pix - 150.0) * 0.16, np.full_like(u, 20.0)], -1)

        dummy_head = hero_marks.head_of(np.zeros((4, 3)), np.array([[0, 1, 2]]), np.zeros((1, 3, 2)), np.array([False]))
        chart_pts = uv_to_chart(uv_corners[:, 0], uv_corners[:, 1])
        world_pts = dummy_head.to_world(chart_pts)
        # Add 2 valid front triangles + 1 degenerate UV triangle + 1 marked-other triangle
        tris = np.array([[0, 1, 2], [0, 2, 3], [0, 1, 2], [0, 1, 2]], dtype='i8')
        tri_uv = np.array([
            [uv_corners[0], uv_corners[1], uv_corners[2]],
            [uv_corners[0], uv_corners[2], uv_corners[3]],
            [[0.1, 0.1], [0.1, 0.1], [0.1, 0.1]],  # degenerate UV det == 0
            [uv_corners[0], uv_corners[1], uv_corners[2]],
        ], dtype='d')
        other = np.array([False, False, False, True])
        return hero_marks.head_of(world_pts, tris, tri_uv, other)

    def test_island_uv_place_curve_measure_and_register(self):
        uv = hero_marks.island_uv(3291.5, 3053.5)
        np.testing.assert_allclose(uv, [0.0, 0.0], atol=1e-12)

        # curve() reproduces quadratic polynomials exactly and clamps outside range
        xs = np.array([0.0, 1.0, 3.0, 6.0])
        ys = 0.5 * xs ** 2 - 2.0 * xs + 3.0
        probe = np.array([0.5, 2.0, 4.5])
        np.testing.assert_allclose(hero_marks.curve(probe, xs, ys), 0.5 * probe ** 2 - 2.0 * probe + 3.0, atol=1e-11)
        self.assertAlmostEqual(float(hero_marks.curve(-5.0, xs, ys)), float(ys[0]), places=10)
        self.assertAlmostEqual(float(hero_marks.curve(99.0, xs, ys)), float(ys[-1]), places=10)

        head = self._build_synthetic_head()
        # Out-of-skin UV raises ValueError
        with self.assertRaises(ValueError):
            hero_marks.place(head, np.array([[0.01, 0.01]]))

        eyes = hero_marks.measure(head)
        self.assertEqual(len(eyes), 2)
        for eye in eyes:
            self.assertEqual(len(eye['x']), 25)
            # Lower lid has larger chart Y than upper lid in the middle of the eye
            self.assertGreater(eye['low'][12], eye['top'][12])
            self.assertGreater(eye['iris'], 5.0)

        # Save/restore face_chart globals around register()
        orig_landmarks = dict(fc.LANDMARKS)
        orig_lids = dict(fc.LIDS)
        orig_lips = dict(fc.LIPS)
        orig_traces = dict(fc.TRACES)
        orig_contours = fc.contours
        try:
            eyes1 = hero_marks.register(head)
            eyes2 = hero_marks.register(head)  # safe to call twice
            self.assertEqual(len(eyes1), len(eyes2))
            self.assertIs(fc.contours.usual, orig_contours)
            self.assertIn(hero_marks.I, fc.LANDMARKS)
            self.assertEqual(fc.LIPS[hero_marks.I], hero_marks.LIPS)
            self.assertEqual(fc.TRACES[hero_marks.I], hero_marks.BROWS)

            # Test contours for Hua Yan (both sides, verifying opposite t direction) and non-25 delegation
            for side in (0, 1):
                c = eyes1[side]['centre']
                t, arch, top_d, low_d, ix, iy = fc.contours(hero_marks.I, side, np.array([c[0]]), np.array([c[1]]))
                self.assertGreater(float(arch[0]), 0.7)
                self.assertAlmostEqual(float(ix[0]), 0.0, places=5)
                self.assertAlmostEqual(float(iy[0]), 0.0, places=5)
                # Shift +1 unit in x: increases t on side=0, decreases t on side=1
                t_plus = fc.contours(hero_marks.I, side, np.array([c[0] + 1.0]), np.array([c[1]]))[0]
                if side == 0:
                    self.assertGreater(float(t_plus[0]), float(t[0]))
                else:
                    self.assertLess(float(t_plus[0]), float(t[0]))
            # Non-hero ID delegates directly to original contours
            res_other = fc.contours(1, 0, np.array([100.0]), np.array([100.0]))
            res_orig = orig_contours(1, 0, np.array([100.0]), np.array([100.0]))
            np.testing.assert_allclose(res_other, res_orig)
        finally:
            fc.LANDMARKS.clear()
            fc.LANDMARKS.update(orig_landmarks)
            fc.LIDS.clear()
            fc.LIDS.update(orig_lids)
            fc.LIPS.clear()
            fc.LIPS.update(orig_lips)
            fc.TRACES.clear()
            fc.TRACES.update(orig_traces)
            fc.contours = orig_contours


# ---------------------------------------------------------------------------
# 9. hero_part.py tests
# ---------------------------------------------------------------------------

class TestHeroPart(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def _build_synthetic_hero_back(self, tex_size: int = 32):
        """Build a 24x24 triangulated back grid (1152 tris) with bare skin, raised rose hair mass,
        tiny noise islands, metal ornament, above-BUN cap, and extra body_slot!=0 tris."""
        nx, nz = 24, 24
        xs = np.linspace(-0.16, 0.16, nx + 1)
        zs = np.linspace(0.95, 1.54, nz + 1)
        gx, gz = np.meshgrid(xs, zs, indexing='ij')
        # Smooth bare back surface y_back = 0.03 + 0.04 * x^2
        gy = 0.03 + 0.04 * gx ** 2
        # Raise a hair rope mass behind the upper back/neck (clear > 0.012m)
        hair_vert = (np.abs(gx) < 0.10) & (gz > 1.24) & (gz < 1.49)
        gy = np.where(hair_vert, gy + 0.025, gy)
        v = np.stack([gx.ravel(), gy.ravel(), gz.ravel()], axis=1)

        tris = []
        tri_uv = []
        # Create 32x32 textures: left half skin RGB (220, 175, 125), right half rose hair RGB (130, 80, 80),
        # bottom-right corner dark neck shadow RGB (50, 45, 45), top-right metal ORM B=220
        tex_d = np.zeros((tex_size, tex_size, 3), dtype='u1')
        tex_d[:, :tex_size // 2] = (220, 175, 125)
        tex_d[:, tex_size // 2:] = (130, 80, 80)
        tex_d[tex_size // 2:, tex_size // 2:] = (50, 45, 45)
        tex_orm = np.zeros((tex_size, tex_size, 3), dtype='u1')
        tex_orm[:6, tex_size - 6:, 2] = 220

        uv_skin = np.array([[0.20, 0.50], [0.22, 0.50], [0.20, 0.52]])
        uv_hair = np.array([[0.70, 0.75], [0.72, 0.75], [0.70, 0.77]])
        uv_dark = np.array([[0.70, 0.20], [0.72, 0.20], [0.70, 0.22]])
        uv_metal = np.array([[0.90, 0.90], [0.92, 0.90], [0.90, 0.92]])

        for ix in range(nx):
            for iz in range(nz):
                a = ix * (nz + 1) + iz
                b = (ix + 1) * (nz + 1) + iz
                c = b + 1
                d = a + 1
                cx = 0.5 * (xs[ix] + xs[ix + 1])
                cz = 0.5 * (zs[iz] + zs[iz + 1])
                in_hair = abs(cx) < 0.095 and 1.25 < cz < 1.485
                # Tiny 2-tri hair speckle inside skin (gets filtered by small-island pass side=True)
                speck_hair = (ix == 3 and iz == 4)
                # Tiny 2-tri skin hole inside hair (gets filled by small-island pass side=False)
                hole_skin = (ix == 12 and iz == 16)
                is_metal = (ix == 22 and iz == 18)
                is_dark = in_hair and 1.38 < cz < 1.46
                uv = uv_metal if is_metal else (uv_skin if hole_skin else (uv_dark if is_dark else (uv_hair if (in_hair or speck_hair) else uv_skin)))
                # Winding so normal points +Y (away from torso back)
                tris.extend([(a, c, b), (a, d, c)])
                tri_uv.extend([uv, uv])

        n_main = len(tris)
        # Append 2 extra triangles with body_slot=1 (jewellery, excluded from cut)
        tris.extend([(0, 1, 2), (1, 2, 3)])
        tri_uv.extend([uv_skin, uv_skin])

        body_slot = np.zeros(len(tris), dtype='i')
        body_slot[n_main:] = 1
        old_slot = np.full(n_main, hc.SKIN, dtype='i')
        old_slot[0] = hc.GOLD
        old_slot[1] = hc.FACE

        d_dict = {
            'body_v': v,
            'body_tri': np.array(tris, dtype='i'),
            'body_uv': np.array(tri_uv, dtype='d'),
            'body_slot': body_slot,
            'old_slot': old_slot,
        }
        return d_dict, tex_d, tex_orm, n_main

    def test_corners_sheet_torso_cut_and_main(self):
        tex_size = 32
        d_dict, tex_d, tex_orm, n_main = self._build_synthetic_hero_back(tex_size)
        maps_dir = self.root / 'pinned_maps'
        maps_dir.mkdir(parents=True)
        Image.fromarray(tex_d).save(maps_dir / 'T_HuaYan_Body_D.png')
        Image.fromarray(tex_orm).save(maps_dir / 'T_HuaYan_Body_ORM.png')
        dump_p = self.root / 'source.npz'
        part_p = self.root / 'hair_part.npz'
        np.savez(dump_p, **d_dict)

        with mock.patch.object(hc, 'PINNED_MAPS', maps_dir), \
             mock.patch.object(hc, 'SIZE', tex_size), \
             mock.patch.object(hc, 'DUMP', dump_p), \
             mock.patch.object(hc, 'PART', part_p):
            img_d = hero_part.sheet('D')
            self.assertEqual(img_d.shape, (tex_size, tex_size, 3))
            sampled = hero_part.corners(np.array([[[0.2, 0.5], [0.22, 0.5], [0.2, 0.52]]]), img_d)
            np.testing.assert_allclose(sampled[0], [220.0, 175.0, 125.0], atol=1.0)

            hair_ids, body_ids = hero_part.cut(d_dict)
            self.assertEqual(len(body_ids), n_main)
            self.assertGreater(len(hair_ids), 260)

            # Behavioral assertions: hair_ids covers the raised rose hair zone, never includes > BUN, GOLD, FACE, or slot!=0
            tri_z = d_dict['body_v'][d_dict['body_tri'][hair_ids]][..., 2].mean(axis=1)
            self.assertTrue((tri_z <= hero_part.BUN).all())
            self.assertNotIn(0, hair_ids)  # GOLD excluded
            self.assertNotIn(1, hair_ids)  # FACE excluded
            self.assertTrue((d_dict['body_slot'][hair_ids] == 0).all())
            # Lower bare skin back triangles (z < 1.15) are NOT classified as hair
            self.assertTrue((tri_z > 1.18).all())

            # main() writes hc.PART and prints summary
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                hero_part.main()
            self.assertTrue(part_p.is_file())
            self.assertIn('Hair triangles', buf.getvalue())
            saved = np.load(part_p)['hair']
            np.testing.assert_array_equal(saved, hair_ids)


if __name__ == '__main__':
    unittest.main()
