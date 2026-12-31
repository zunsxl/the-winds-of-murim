"""Read the delivered FBX files without Blender or Unreal: what every corner of every triangle has, by material slot.

    read(path)     {slot: Corners}, points in the bind pose in Unreal's centimetres (+X the person's left, +Y ahead, +Z up)
"""
from dataclasses import dataclass
from pathlib import Path
import struct
import zlib

import numpy as np

STAGE = Path(__file__).resolve().parents[3] / 'Staging/Characters/ShuangjinR2'
CLOTH = STAGE.parent / 'Residents/Cloth'
LEVELS = 'FBX', 'LOD1', 'LOD2'
AHEAD = np.array((1., -1., 1.))         # the file has rig axes in cm. Unreal mirrors Y, and V runs downwards
FLIP = np.array((1., -1.))
ARRAYS = {b'f': '<f4', b'd': '<f8', b'l': '<i8', b'i': '<i4', b'b': 'u1'}
SINGLE = {b'Y': '<h', b'C': '<?', b'I': '<i', b'F': '<f', b'D': '<d', b'L': '<q'}


@dataclass
class Corners:
    """Three rows per triangle, in the order of the file."""
    rest: np.ndarray
    main: np.ndarray
    detail: np.ndarray
    normal: np.ndarray
    dye: np.ndarray
    mesh: np.ndarray            # name of the mesh object, one per corner


def _node(data, at, wide):
    head = '<QQQB' if wide else '<IIIB'
    end, count, _, size = struct.unpack_from(head, data, at)
    at += struct.calcsize(head)
    if not end:
        return None, at
    name, at = data[at:at + size].decode(), at + size
    values = []
    for _ in range(count):
        kind, at = data[at:at + 1], at + 1
        if kind in SINGLE:
            values.append(struct.unpack_from(SINGLE[kind], data, at)[0])
            at += struct.calcsize(SINGLE[kind])
        elif kind in ARRAYS:
            n, packed, length = struct.unpack_from('<III', data, at)
            raw = data[at + 12:at + 12 + length]
            values.append(np.frombuffer(zlib.decompress(raw) if packed else raw, ARRAYS[kind], n))
            at += 12 + length
        elif kind in (b'S', b'R'):
            n, = struct.unpack_from('<I', data, at)
            values.append(bytes(data[at + 4:at + 4 + n]))
            at += 4 + n
        else:
            raise ValueError(f'Unknown kind of value {kind}')
    inside = []
    while at < end:
        child, at = _node(data, at, wide)
        if child is None:
            break
        inside.append(child)
    return (name, values, inside), end


def tree(path):
    data = Path(path).read_bytes()
    if data[:18] != b'Kaydara FBX Binary':
        raise ValueError(f'{path} is no binary FBX file')
    wide, at, out = struct.unpack_from('<I', data, 23)[0] >= 7500, 27, []
    while True:
        node, at = _node(data, at, wide)
        if node is None:
            return out
        out.append(node)


def _find(nodes, name):
    return [n for n in nodes if n[0] == name]


def _one(nodes, name):
    found = _find(nodes, name)
    return found[0][1][0] if found else None


def _layer(node, data, index, corners, owner, width):
    """A layer element as one row per corner."""
    by, how = _one(node[2], 'MappingInformationType'), _one(node[2], 'ReferenceInformationType')
    values = _one(node[2], data).reshape(-1, width)
    pick = np.arange(len(corners)) if by == b'ByPolygonVertex' else corners if by in (b'ByVertice', b'ByVertex') else owner
    if by not in (b'ByPolygonVertex', b'ByVertice', b'ByVertex', b'ByPolygon'):
        raise ValueError(f'Unknown mapping {by}')
    return values[_one(node[2], index)[pick] if how == b'IndexToDirect' else pick]


def _called(value):
    return value.split(b'\0')[0].decode()


def _slot_of(parts, count):
    """The number of the material on each triangle."""
    found = _find(parts, 'LayerElementMaterial')
    which = _one(found[0][2], 'Materials') if found else np.zeros(1, 'i4')
    return np.broadcast_to(which, count) if len(which) == 1 else which


def read(path):
    """{slot without M_SJ2_: Corners}."""
    top = {n[0]: n for n in tree(path)}
    objects = top['Objects'][2]
    links = [(c[1][1], c[1][2]) for c in _find(top['Connections'][2], 'C') if c[1][0] == b'OO']
    names = {n[1][0]: _called(n[1][1]) for n in objects if n[0] in ('Model', 'Material')}
    out = {}
    for shape in (n for n in objects if n[0] == 'Geometry' and n[1][2] == b'Mesh'):
        model, = [b for a, b in links if a == shape[1][0]]
        slots = [names[a] for a, b in links if b == model and any(n[0] == 'Material' and n[1][0] == a for n in objects)]
        parts = shape[2]
        points = _one(parts, 'Vertices').reshape(-1, 3)
        ends = _one(parts, 'PolygonVertexIndex')
        corners = np.where(ends < 0, -ends - 1, ends)
        if len(ends) % 3 or not (ends[2::3] < 0).all():
            raise ValueError(f'{path} has faces with more than three corners')
        owner = np.repeat(np.arange(len(ends) // 3), 3)
        uvs = {_one(n[2], 'Name'): _layer(n, 'UV', 'UVIndex', corners, owner, 2) for n in _find(parts, 'LayerElementUV')}
        listed = list(uvs.values())
        normal = _layer(_find(parts, 'LayerElementNormal')[0], 'Normals', 'NormalsIndex', corners, owner, 3)
        dye = _find(parts, 'LayerElementColor')
        dye = _layer(dye[0], 'Colors', 'ColorIndex', corners, owner, 4) if dye else np.ones((len(corners), 4))
        which = _slot_of(parts, len(ends) // 3)
        for k in np.unique(which):
            mine = np.repeat(which == k, 3)
            row = Corners(points[corners[mine]] * AHEAD, *(uv[mine] * FLIP + (0., 1.) for uv in (listed[0], listed[min(1, len(listed) - 1)])),
                          normal[mine] * AHEAD, dye[mine], np.full(mine.sum(), names[model]))
            slot = slots[k].removeprefix('M_SJ2_')
            old = out.get(slot)
            out[slot] = row if old is None else Corners(*(np.concatenate((getattr(old, f), getattr(row, f))) for f in Corners.__dataclass_fields__))
    return out


def delivered(stem, folder):
    return read(STAGE / folder / f'{stem}.fbx')


def level(stem, folder):
    """The mesh that the game shows: with its cloth joints, if somebody designed them (cloth_rig.py), else the delivered one."""
    if (CLOTH / f'{stem.split("_")[2]}.npz').is_file():
        import cloth_rig
        return read(cloth_rig.current(int(stem.split('_')[2]), stem) / folder / f'{stem}.fbx')
    return delivered(stem, folder)


# Writing -----------------------------------------------------------------------------------------------------------------

PADS = {np.dtype('<f8'): b'd', np.dtype('<i4'): b'i'}
FOOT = bytes.fromhex('fabcab09d0c8d466b176fb831cf7267e'), bytes.fromhex('f85a8c6adef5d97eece90ce3758f290b')
# A reader takes a file for corrupted unless these agree with the first half of FOOT.
FILE_ID, BORN = bytes.fromhex('28b32aebb624ccc2bfc8b02aa92bfcf1'), '1970-01-01 10:00:00:000'


class Long(int):
    """An identity, which FBX keeps in 64 bits."""


def _value(v):
    if isinstance(v, np.ndarray):
        packed = zlib.compress(v.tobytes(), 6)
        return PADS[v.dtype] + struct.pack('<III', v.size, 1, len(packed)) + packed
    if isinstance(v, (bytes, str)):
        raw = v.encode() if isinstance(v, str) else v
        return (b'S' if isinstance(v, str) else b'R') + struct.pack('<I', len(raw)) + raw
    if isinstance(v, bool):
        return b'C' + struct.pack('<?', v)
    if isinstance(v, Long):
        return b'L' + struct.pack('<q', v)
    return b'D' + struct.pack('<d', v) if isinstance(v, float) else b'I' + struct.pack('<i', v)


def _bytes(node, at, last=False):
    name, values, inside = node
    body = b''.join(map(_value, values))
    head = 13 + len(name)
    out, here = [], at + head + len(body)
    for k, child in enumerate(inside, 1):
        out.append(_bytes(child, here, k == len(inside)))
        here += len(out[-1])
    if inside or not (values or last):                  # an empty node ends like a full one, unless it is the last
        out.append(bytes(13))
        here += 13
    return struct.pack('<IIIB', here, len(values), len(body), len(name)) + name.encode() + body + b''.join(out)


def _file(nodes):
    """A binary FBX 7.4 file, laid out as Blender lays it out."""
    out = b'Kaydara FBX Binary  \0\x1a\0' + struct.pack('<I', 7400)
    for k, node in enumerate(nodes, 1):
        out += _bytes(node, len(out), k == len(nodes))
    out += bytes(13) + FOOT[0] + bytes(4)
    out += bytes(-len(out) % 16 or 16)
    return out + struct.pack('<I', 7400) + bytes(120) + FOOT[1]


def _p(name, kind, label, flags, *values):
    return 'P', [name, kind, label, flags, *values], []


def _wires(name, tag, values, index_tag, width, number=0, label=''):
    """A layer element with one row per corner, each different row kept once."""
    rows, index = np.unique(values, axis=0, return_inverse=True)
    return name, [number], [('Version', [101], []), ('Name', [label], []), ('MappingInformationType', ['ByPolygonVertex'], []),
                            ('ReferenceInformationType', ['IndexToDirect'], []), (tag, [np.ascontiguousarray(rows, '<f8').reshape(-1)], []),
                            (index_tag, [index.reshape(-1).astype('<i4')], [])]


def write(path, name, slots, uvs=2):
    """Save {slot with its prefix: Corners} as one mesh. The bind pose, the axes and the order of corners are those of read()."""
    slots = {k: c for k, c in slots.items() if len(c.rest)}
    joined = Corners(*(np.concatenate([getattr(c, f) for c in slots.values()]) for f in Corners.__dataclass_fields__))
    points, corner = np.unique(joined.rest * AHEAD, axis=0, return_inverse=True)
    index = corner.reshape(-1).astype('<i4')
    index[2::3] = -index[2::3] - 1
    owner = np.repeat(np.arange(len(slots)), [len(c.rest) // 3 for c in slots.values()]).astype('<i4')
    called = lambda text, kind: f'{text}\0\1{kind}'
    layers = [_wires('LayerElementNormal', 'Normals', joined.normal * AHEAD, 'NormalsIndex', 3),
              _wires('LayerElementColor', 'Colors', joined.dye, 'ColorIndex', 4, label='Dye'),
              *(_wires('LayerElementUV', 'UV', (uv - (0., 1.)) * FLIP, 'UVIndex', 2, n, called_uv)
                for n, (uv, called_uv) in enumerate(((joined.main, 'UVMap'), (joined.detail, 'Detail'))[:uvs])),
              ('LayerElementMaterial', [0], [('Version', [101], []), ('Name', [''], []), ('MappingInformationType', ['ByPolygon'], []),
                                             ('ReferenceInformationType', ['IndexToDirect'], []), ('Materials', [owner], [])])]
    element = lambda kind, n: ('LayerElement', [], [('Type', [kind], []), ('TypedIndex', [n], [])])
    shape = ('Geometry', [Long(1001), called(name, 'Geometry'), 'Mesh'], [
        ('Properties70', [], []), ('GeometryVersion', [124], []), ('Vertices', [np.ascontiguousarray(points, '<f8').reshape(-1)], []),
        ('PolygonVertexIndex', [index], []), *layers,
        ('Layer', [0], [('Version', [100], []), *(element(n[0], 0) for n in layers if n[1][0] == 0)]),
        *([('Layer', [1], [('Version', [100], []), element('LayerElementUV', 1)])] if uvs > 1 else [])])
    model = ('Model', [Long(1002), called(name, 'Model'), 'Mesh'], [
        ('Version', [232], []), ('Properties70', [], [_p('Lcl Rotation', 'Lcl Rotation', '', 'A', -90., 0., 0.), _p('InheritType', 'enum', '', '', 1)]),
        ('Shading', [True], []), ('Culling', ['CullingOff'], [])])
    paints = [('Material', [Long(2000 + k), called(slot, 'Material'), ''], [('Version', [102], []), ('ShadingModel', ['Phong'], []), ('MultiLayer', [0], []),
                                                                            ('Properties70', [], [])]) for k, slot in enumerate(slots)]
    count = lambda kind, n: ('ObjectType', [kind], [('Count', [n], [])])
    whole = lambda key, value: _p(key, 'int', 'Integer', '', value)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(_file([
        ('FBXHeaderExtension', [], [('FBXHeaderVersion', [1003], []), ('FBXVersion', [7400], []), ('EncryptionType', [0], []), ('Creator', ['things_fbx.py'], [])]),
        ('FileId', [FILE_ID], []), ('CreationTime', [BORN], []), ('Creator', ['things_fbx.py'], []),
        ('GlobalSettings', [], [('Version', [1000], []), ('Properties70', [], [
            whole('UpAxis', 1), whole('UpAxisSign', 1), whole('FrontAxis', 2), whole('FrontAxisSign', 1), whole('CoordAxis', 0), whole('CoordAxisSign', 1),
            _p('UnitScaleFactor', 'double', 'Number', '', 1.), _p('OriginalUnitScaleFactor', 'double', 'Number', '', 1.)])]),
        ('Documents', [], [('Count', [1], []), ('Document', [Long(1), 'Scene', 'Scene'], [('Properties70', [], []), ('RootNode', [Long(0)], [])])]),
        ('References', [], []),
        ('Definitions', [], [('Version', [100], []), ('Count', [3 + len(paints)], []), count('GlobalSettings', 1), count('Model', 1), count('Geometry', 1),
                             count('Material', len(paints))]),
        ('Objects', [], [shape, model, *paints]),
        ('Connections', [], [('C', ['OO', Long(1002), Long(0)], []), ('C', ['OO', Long(1001), Long(1002)], []),
                             *(('C', ['OO', Long(2000 + k), Long(1002)], []) for k in range(len(paints)))])]))
