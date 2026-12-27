"""A structural check of a binary glTF against the 2.0 specification. NumPy only, no Blender.

    python -B check_gltf.py Staging/Characters/ShuangjinR2/GLB/*.glb

It stands in for the Khronos gltf-validator, which needs Node and is not installed here. It covers the rules that a
skinned, textured character can break: layout, ranges, alignment, unit vectors, weights, joints, morphs, images and
references. It does not replace the official validator before release.
"""
import json
from pathlib import Path
import struct
import sys

import numpy as np

WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}
KIND = {5120: '<i1', 5121: '<u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
KNOWN = {'KHR_texture_transform', 'KHR_materials_specular'}


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def need(self, ok, text):
        if not ok:
            self.errors.append(text)
        return bool(ok)

    def wish(self, ok, text):
        if not ok:
            self.warnings.append(text)


def load(path):
    data = Path(path).read_bytes()
    magic, version, length = struct.unpack_from('<4sII', data)
    if magic != b'glTF' or version != 2 or length != len(data) or length % 4:
        raise ValueError('Bad GLB header')
    size, kind = struct.unpack_from('<I4s', data, 12)
    if kind != b'JSON' or size % 4:
        raise ValueError('Bad JSON chunk')
    doc = json.loads(data[20:20 + size])
    count, kind = struct.unpack_from('<I4s', data, 20 + size)
    if kind != b'BIN\0' or count % 4 or 28 + size + count != len(data):
        raise ValueError('Bad binary chunk')
    return doc, memoryview(data)[28 + size:]


def accessor(doc, buf, index, r):
    """The values of one accessor, sparse parts included."""
    a = doc['accessors'][index]
    kind, width = np.dtype(KIND[a['componentType']]), WIDTH[a['type']]

    def block(view_index, offset, dtype, count, columns):
        view = doc['bufferViews'][view_index]
        step = view.get('byteStride', dtype.itemsize * columns)
        start = view.get('byteOffset', 0) + offset
        end = offset + step * (count - 1) + dtype.itemsize * columns
        if not r.need(end <= view['byteLength'], f'accessor {index} runs past its buffer view'):
            return None
        r.need(start % dtype.itemsize == 0 and step % dtype.itemsize == 0, f'accessor {index} is not aligned')
        return np.ndarray((count, columns), dtype, buf, offset=start, strides=(step, dtype.itemsize))

    if 'bufferView' in a:
        out = block(a['bufferView'], a.get('byteOffset', 0), kind, a['count'], width)
        out = None if out is None else out.copy()
    else:
        out = np.zeros((a['count'], width), kind)
    if 'sparse' in a and out is not None:
        s = a['sparse']
        at = block(s['indices']['bufferView'], s['indices'].get('byteOffset', 0),
                   np.dtype(KIND[s['indices']['componentType']]), s['count'], 1)
        new = block(s['values']['bufferView'], s['values'].get('byteOffset', 0), kind, s['count'], width)
        if at is not None and new is not None:
            at = at[:, 0].astype('i8')
            r.need((np.diff(at) > 0).all() and at[-1] < a['count'], f'accessor {index} has bad sparse indices')
            out[at] = new
    if out is not None and kind.kind == 'f':
        r.need(np.isfinite(out).all(), f'accessor {index} is not finite')
    for key, pick in (('min', np.min), ('max', np.max)):
        if key in a and out is not None:
            r.need(np.allclose(pick(out, axis=0), a[key], rtol=0, atol=2e-6), f'accessor {index} has a wrong {key}')
    return out


def unit(values, columns=3):
    return np.abs(np.linalg.norm(values[:, :columns].astype('d'), axis=1) - 1.) < .0055


def primitive(doc, buf, name, prim, joints, r):
    attrs = prim['attributes']
    data = {k: accessor(doc, buf, v, r) for k, v in attrs.items()}
    count = {len(v) for v in data.values() if v is not None}
    r.need(len(count) == 1, f'{name}: attribute lengths differ')
    n = len(data['POSITION'])
    r.need('min' in doc['accessors'][attrs['POSITION']], f'{name}: positions have no bounds')
    if r.need('NORMAL' in data, f'{name}: no normals'):
        r.need(unit(data['NORMAL']).all(), f'{name}: {int((~unit(data["NORMAL"])).sum())} normals are not unit length')
    if r.need('TANGENT' in data, f'{name}: no tangents'):
        t = data['TANGENT']
        r.need(unit(t).all(), f'{name}: {int((~unit(t)).sum())} tangents are not unit length')
        r.need((np.abs(t[:, 3]) == 1.).all(), f'{name}: tangent handedness is not 1 or -1')
        r.wish((np.abs(np.einsum('ij,ij->i', t[:, :3], data['NORMAL'])) < .02).all(), f'{name}: tangents lean on normals')
    index = accessor(doc, buf, prim['indices'], r)[:, 0].astype('i8')
    r.need(len(index) % 3 == 0 and index.max() < n, f'{name}: indices out of range')
    r.need(index.max() < np.iinfo(KIND[doc['accessors'][prim['indices']]['componentType']][1:]).max,
           f'{name}: an index equals the restart value')
    tri = index.reshape(-1, 3)
    same = (tri[:, 0] == tri[:, 1]) | (tri[:, 1] == tri[:, 2]) | (tri[:, 0] == tri[:, 2])
    r.need(not same.any(), f'{name}: {int(same.sum())} triangles repeat a corner')
    r.wish(len(np.unique(index)) == n, f'{name}: {n - len(np.unique(index))} unused vertices')
    if r.need({'JOINTS_0', 'WEIGHTS_0'} <= data.keys(), f'{name}: not skinned'):
        w = data['WEIGHTS_0'].astype('d')
        if data['WEIGHTS_0'].dtype.kind == 'u':
            w /= np.iinfo(data['WEIGHTS_0'].dtype).max
        r.need((np.abs(w.sum(axis=1) - 1.) < 5e-4).all(), f'{name}: weights do not add up to 1')
        r.need((w >= 0.).all(), f'{name}: negative weights')
        r.need(data['JOINTS_0'].max() < joints, f'{name}: joint out of range')
        r.wish(not ((w == 0.) & (data['JOINTS_0'] > 0)).any(), f'{name}: joints listed with zero weight')
        r.need('JOINTS_1' not in data, f'{name}: more than four influences')
    mat = doc['materials'][prim['material']] if r.need('material' in prim, f'{name}: no material') else {}
    for key, info in textures(mat):
        extra = info.get('extensions', {}).get('KHR_texture_transform', {})
        r.need(f'TEXCOORD_{extra.get("texCoord", info.get("texCoord", 0))}' in data, f'{name}: {key} needs a missing UV set')
    if 'COLOR_0' in data and data['COLOR_0'].dtype.kind == 'f':
        r.need((data['COLOR_0'] >= 0.).all() and (data['COLOR_0'] <= 1.).all(), f'{name}: vertex colour out of range')
    for k, target in enumerate(prim.get('targets', ())):
        for key, index in target.items():
            moved = accessor(doc, buf, index, r)
            r.need(moved is not None and len(moved) == n, f'{name}: shape {k} {key} has a wrong length')
    return n, len(tri)


def textures(mat):
    pbr = mat.get('pbrMetallicRoughness', {})
    rows = [(k, pbr[k]) for k in ('baseColorTexture', 'metallicRoughnessTexture') if k in pbr]
    rows += [(k, mat[k]) for k in ('normalTexture', 'occlusionTexture', 'emissiveTexture') if k in mat]
    for ext in mat.get('extensions', {}).values():
        rows += [(k, v) for k, v in ext.items() if k.endswith('Texture')]
    return rows


def container(doc, buf, r):
    """Version, buffer, buffer views and extensions."""
    r.need(doc.get('asset', {}).get('version') == '2.0', 'Wrong asset version')
    r.need(len(doc['buffers']) == 1 and 'uri' not in doc['buffers'][0], 'The file depends on another buffer')
    r.need(0 <= len(buf) - doc['buffers'][0]['byteLength'] < 4, 'Buffer length differs from the chunk')
    for k, view in enumerate(doc['bufferViews']):
        r.need(view.get('byteOffset', 0) + view['byteLength'] <= doc['buffers'][0]['byteLength'], f'buffer view {k} out of range')
    used = set(doc.get('extensionsUsed', ()))
    r.need(used <= KNOWN, f'Unknown extensions {sorted(used - KNOWN)}')
    said = {e for m in doc['materials'] for e in m.get('extensions', {})} | \
        {e for m in doc['materials'] for _, i in textures(m) for e in i.get('extensions', {})}
    r.need(said <= used, 'An extension is used and not declared')
    r.wish(used <= said, 'An extension is declared and not used')


def node_tree(doc, r):
    parent = {}
    for k, node in enumerate(doc['nodes']):
        for kid in node.get('children', ()):
            r.need(kid not in parent, f'node {kid} has two parents')
            parent[kid] = k
        if 'rotation' in node:
            r.need(abs(np.linalg.norm(node['rotation']) - 1.) < 1e-4, f'node {k} rotation is not a unit quaternion')
    for k in range(len(doc['nodes'])):
        seen, at = set(), k
        while at in parent and at not in seen:
            seen.add(at)
            at = parent[at]
        r.need(at not in seen, f'node {k} sits in a loop')
    r.need(all(k not in parent for s in doc['scenes'] for k in s['nodes']), 'A scene root has a parent')


def materials(doc, r):
    """Every material points to textures that are there, and every texture is used."""
    needed = set()
    for mat in doc['materials']:
        for key, info in textures(mat):
            if r.need(info['index'] < len(doc['textures']), f'{mat["name"]}: {key} points nowhere'):
                needed.add(info['index'])
        r.need(mat.get('alphaMode', 'OPAQUE') in ('OPAQUE', 'MASK', 'BLEND'), f'{mat["name"]}: bad alpha mode')
        r.need('alphaCutoff' not in mat or mat.get('alphaMode') == 'MASK', f'{mat["name"]}: cutoff without mask')
    r.wish(needed == set(range(len(doc['textures']))), 'Unused textures')


def images(doc, buf, r):
    """{name: [width, height]} of the embedded pictures."""
    sizes = {}
    for image in doc['images']:
        if not r.need('bufferView' in image and image.get('mimeType') == 'image/png', f'{image.get("name")}: not embedded'):
            continue
        start = doc['bufferViews'][image['bufferView']].get('byteOffset', 0)
        head = bytes(buf[start:start + 24])
        if r.need(head[:8] == b'\x89PNG\r\n\x1a\n', f'{image["name"]}: not a PNG'):
            w, h = struct.unpack('>II', head[16:24])
            sizes[image['name']] = [w, h]
            r.wish(not (w & (w - 1) or h & (h - 1)), f'{image["name"]}: {w} x {h} is not a power of two')
    return sizes


def check(path):
    r = Report()
    try:
        doc, buf = load(path)
    except (ValueError, struct.error) as error:
        return {'file': Path(path).name, 'errors': [str(error)], 'warnings': []}
    container(doc, buf, r)
    node_tree(doc, r)
    r.need(len(doc['skins']) == 1, f'{len(doc["skins"])} skins')
    skin = doc['skins'][0]
    joints = skin['joints']
    bind = accessor(doc, buf, skin['inverseBindMatrices'], r)
    r.need(len(bind) == len(joints) and (np.abs(bind[:, (3, 7, 11)]) < 1e-6).all() and (bind[:, 15] == 1.).all(),
           'Bad inverse bind matrices')
    total = [0, 0]
    for mesh in doc['meshes']:
        sizes = {len(p.get('targets', ())) for p in mesh['primitives']}
        r.need(len(sizes) == 1, f'{mesh["name"]}: primitives differ in face shapes')
        shapes = max(sizes)
        r.need(len(mesh.get('extras', {}).get('targetNames', ())) == shapes, f'{mesh["name"]}: face shapes without names')
        for k, prim in enumerate(mesh['primitives']):
            n, t = primitive(doc, buf, f'{mesh["name"]}[{k}]', prim, len(joints), r)
            total[0] += n
            total[1] += t
    r.need({n['skin'] for n in doc['nodes'] if 'mesh' in n and 'skin' in n} == {0}
           and all('skin' in n for n in doc['nodes'] if 'mesh' in n), 'A mesh is not bound to the skin')
    materials(doc, r)
    sizes = images(doc, buf, r)
    return {'file': Path(path).name, 'errors': r.errors, 'warnings': r.warnings, 'joints': len(joints), 'vertices': total[0],
            'triangles': total[1], 'materials': [m['name'] for m in doc['materials']], 'images': sizes,
            'megabytes': round(Path(path).stat().st_size / 1e6, 1)}


if __name__ == '__main__':
    rows = [check(p) for p in sys.argv[1:]]
    for row in rows:
        print(row['file'], len(row['errors']), 'errors', len(row['warnings']), 'warnings', *row['errors'], *row['warnings'], sep='\n  ')
    sys.exit(any(row['errors'] for row in rows))
