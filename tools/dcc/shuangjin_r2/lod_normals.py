"""Repair only the invalid base mesh normals in a resident LOD exported by Blender 5.2.

Do this on the exported triangles, after scaling and evaluating custom normals. A Blender
reimport can weld or drop faces, so round-trip only the file's typed FBX properties here.
"""
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np


def _bad(normals):
    return ~(np.abs(np.linalg.norm(normals, axis=1) - 1.) <= 1e-4)


def corrected(points, polygon, mapping, normals, indices):
    """Return a repaired polygon-corner layer, or None when the indexed normals are already sound.

    A collapse can leave two faces on top of each other with opposite winding. Their smooth
    vertex normals cancel, as can the mean at a fold. Keep every valid shading direction as
    supplied. Only the affected corners get the geometric normal of their own triangle.
    """
    if mapping not in (b'ByVertice', b'ByPolygonVertex'):
        raise ValueError(f'Unsupported normal mapping {mapping!r}')
    tri = polygon.reshape(-1, 3).copy()
    if np.any(tri[:, :2] < 0) or np.any(tri[:, 2] >= 0):
        raise ValueError('Expected triangles in the reduced mesh')
    tri[:, 2] = ~tri[:, 2]
    per_point = mapping == b'ByVertice'
    if len(indices) != (len(points) if per_point else polygon.size) or (tri >= len(points)).any():
        raise ValueError('Inconsistent LOD corner and point counts')
    if (indices < 0).any() or (indices >= len(normals)).any():
        raise ValueError('Invalid LOD normal index')
    bad = _bad(normals)
    if not bad.any():
        return None
    ids = indices[tri.ravel()] if per_point else indices.copy()
    affected = np.flatnonzero(bad[ids])
    if len(np.unique(ids[affected])) != bad.sum():
        raise ValueError('Cannot repair a normal without a triangle')
    a, b, c = points[tri[affected // 3]].transpose(1, 0, 2)
    face = np.cross(b - a, c - a)
    length = np.linalg.norm(face, axis=1)
    if not np.all(np.isfinite(length) & (length > 0.)):
        raise ValueError('Cannot repair a normal on a collapsed triangle')
    face /= length[:, None]
    # Keep existing indices for every good corner. Reuse the bad rows first and
    # append the other directions so coincident front and back faces stay distinct.
    rows = np.flatnonzero(bad)
    fixed = np.concatenate((normals, face[len(rows):]))
    fixed[rows] = face[:len(rows)]
    ids[affected] = np.concatenate((rows, np.arange(len(normals), len(fixed))))
    if _bad(fixed).any():
        raise ValueError('The geometric fallback did not produce unit normals')
    return fixed, ids, len(affected)


def _child(node, name):
    child, = (e for e in node.elems if e.id == name)
    return child


def _array(old, values):
    if np.asarray(old).dtype != values.dtype:
        raise ValueError('Normal array precision changed')
    out = array(old.typecode)
    out.frombytes(values.tobytes())
    return out


def repair_layers(root):
    """Edit only the indexed base mesh layers. Shape-key normals are deltas and must stay as they are."""
    count = 0
    meshes = [e for e in _child(root, b'Objects').elems if e.id == b'Geometry' and e.props[2] == b'Mesh']
    if not meshes:
        raise ValueError('No base mesh in the reduced FBX')
    for mesh in meshes:
        layer = _child(mesh, b'LayerElementNormal')
        if _child(layer, b'ReferenceInformationType').props[0] != b'IndexToDirect':
            raise ValueError('Expected indexed normals from Blender')
        mapping = _child(layer, b'MappingInformationType')
        normals, indices = _child(layer, b'Normals'), _child(layer, b'NormalsIndex')
        result = corrected(np.asarray(_child(mesh, b'Vertices').props[0]).reshape(-1, 3),
                           np.asarray(_child(mesh, b'PolygonVertexIndex').props[0]), mapping.props[0],
                           np.asarray(normals.props[0]).reshape(-1, 3), np.asarray(indices.props[0]))
        if result is None:
            continue
        fixed, ids, corners = result
        normals.props[0] = _array(normals.props[0], fixed)
        indices.props[0] = _array(indices.props[0], ids)
        mapping.props[0] = b'ByPolygonVertex'
        count += corners
    return count


def _encoded(root):
    """Move Blender's parsed elements into its binary writer, retaining each property's type."""
    from io_scene_fbx import data_types, encode_bin
    kinds = ('bool char int8 int16 int32 int64 float32 float64 bytes string '
             'bool_array byte_array int32_array int64_array float32_array float64_array')
    add = {getattr(data_types, k.upper()): getattr(encode_bin.FBXElem, 'add_' + k) for k in kinds.split()}

    def encode(node):
        out = encode_bin.FBXElem(node.id)
        for kind, value in zip(node.props_type, node.props, strict=True):
            add[kind](out, value)
        out.elems.extend(map(encode, node.elems))
        return out

    return encode(root)


def repair(path):
    """Repair a freshly exported LOD in place, replacing it only after a complete readback."""
    if path.parent.name not in ('LOD1', 'LOD2') or not path.match('SK_SJ2_*.fbx'):
        raise ValueError(f'{path} is not a second-pass LOD file')
    from io_scene_fbx import encode_bin, parse_fbx

    root, version = parse_fbx.parse(str(path))
    count = repair_layers(root)
    if count:
        with TemporaryDirectory(dir=path.parent) as temp:
            out = Path(temp) / path.name
            encode_bin.write(str(out), _encoded(root), version)
            if parse_fbx.parse(str(out)) != (root, version):
                raise ValueError(f'{path.name}: FBX changed on readback')
            out.replace(path)
    return count
