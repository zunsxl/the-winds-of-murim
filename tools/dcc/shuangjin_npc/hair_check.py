"""Inspect the exported Shuangjin GLB cards in bind space. No DCC or source caches.

Run with Python 3.12, NumPy, SciPy and Pillow. --json writes to stdout.
Invalid exports fail; distance and bend outliers are visual review suggestions.
"""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.dont_write_bytecode = True
from audit import ART, STAGE, check, checksum
from roster import PEOPLE


NAPE = {1, 3, 6, 7, 8, 9, 11, 19, 20, 23, 24}
TAIL = {2, 17, 21, 22}


def length(x):
    return np.linalg.norm(x, axis=-1)


def dot(a, b):
    return np.einsum('...i,...i->...', a, b)


def unit(v):
    return v / np.maximum(length(v)[..., None], 1.e-15)


def distance(p, faces):
    """Exact point/triangle distance, including edges and vertices."""
    a, b, c = faces.transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    inside = length(n) > 1.e-14
    best = np.full(len(p), np.inf)
    for start, end in ((a, b), (b, c), (c, a)):
        d, v = end - start, p - start
        inside &= dot(np.cross(d, v), n) >= 0
        t = np.clip(dot(d, v) / np.maximum(dot(d, d), 1.e-20), 0, 1)
        best = np.minimum(best, length(v - t[:, None] * d))
    return np.where(inside, abs(dot(p - a, unit(n))), best)


def proximity(points, faces):
    """Signed mm from the sculpt, using the closest triangle's outward side.

    The distance is exact. The sign at shared edges is a local estimate.
    Use a vertex upper bound and enclosing spheres to prune distant faces.
    """
    hi = cKDTree(faces.reshape(-1, 3)).query(points)[0]
    outside = np.ones(len(points), dtype=bool)
    mid = faces.mean(axis=1)
    radius = length(faces - mid[:, None]).max(axis=1)
    bins = np.ceil(np.log2(np.maximum(radius, .001)))
    for size in np.unique(bins):
        ids = np.flatnonzero(bins == size)
        tree = cKDTree(mid[ids])
        for start in range(0, len(points), 128):
            block = slice(start, start + 128)
            hits = tree.query_ball_point(points[block], hi[block] + radius[ids].max())
            counts = np.fromiter(map(len, hits), dtype=int)
            if not counts.sum():
                continue
            i = np.repeat(np.arange(len(hits)) + start, counts)
            j = ids[np.concatenate(hits).astype(int)]
            dist = distance(points[i], faces[j])
            np.minimum.at(hi, i, dist)
            nearest = dist <= hi[i] + 1.e-12
            i, j = i[nearest], j[nearest]
            a, b, c = faces[j].transpose(1, 0, 2)
            outside[i] = dot(points[i] - a, np.cross(b - a, c - a)) >= 0
    return np.where(outside, hi, -hi) * 1000


class GLB:
    def __init__(self, path):
        data = path.read_bytes()
        magic, ver, size, n, tag = struct.unpack_from('<4sIII4s', data)
        check((magic, ver, size, tag) == (b'glTF', 2, len(data), b'JSON'), 'Invalid GLB')
        self.doc = json.loads(data[20:20+n])
        self.buf = memoryview(data)[28+n:]
        check(struct.unpack_from('<I4s', data, 20+n) == (len(self.buf), b'BIN\0'), 'Missing BIN')

    def array(self, index):
        a = self.doc['accessors'][index]
        view = self.doc['bufferViews'][a['bufferView']]
        start = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        dtype = np.dtype({5121:'u1', 5123:'<u2', 5125:'<u4', 5126:'<f4'}[a['componentType']])
        dim = {'SCALAR':1, 'VEC2':2, 'VEC3':3, 'VEC4':4, 'MAT4':16}[a['type']]
        stride = view.get('byteStride', dim * dtype.itemsize)
        out = np.ndarray((a['count'], dim), dtype, self.buf, start, (stride, dtype.itemsize))
        if a.get('normalized'):
            return out / np.iinfo(dtype).max
        return out.astype(float) if dtype.kind == 'f' else out

    def atlas(self, mat):
        check(mat['name'] == 'M_SJ_Fibres' and mat['alphaMode'] == 'MASK'
              and mat['doubleSided'], 'Invalid fibre material')
        tex = mat['pbrMetallicRoughness']['baseColorTexture']['index']
        image = self.doc['images'][self.doc['textures'][tex]['source']]
        view = self.doc['bufferViews'][image['bufferView']]
        start = view.get('byteOffset', 0)
        with Image.open(BytesIO(self.buf[start:start + view['byteLength']])) as im:
            alpha = np.asarray(im.getchannel('A')) / 255.
        return [float(np.mean(lane >= mat.get('alphaCutoff', .5)))
                for lane in np.hsplit(alpha, 4)]


def inspect_card(indices, faces, a, gaps, names, head, coverage, person):
    # The exported atlas has V=1 at the root. Lane zero is shared by fine
    # beard and temple locks, distinguished here via the head bind position.
    uv = a['TEXCOORD_0'][indices]
    lane = int(4 * uv[:, 0].mean())
    check(0 <= lane < 4 and np.all((uv[:, 0] * 4 - lane >= 0)
          & (uv[:, 0] * 4 - lane <= 1)), 'UV crosses fibre lanes')
    check(.001 < coverage[lane] < 1, 'Empty or opaque atlas lane', lane)
    v, row = np.unique(uv[:, 1], return_inverse=True)
    check(len(v) >= 2 and .9 < v[-1] <= 1. and 0. <= v[0] < .1, 'Missing root or tip UV')
    rows = [indices[row == k] for k in reversed(range(len(v)))]
    root = rows[0]
    xyz = a['POSITION']
    _, height, forward = xyz[root].mean(axis=0) - head
    # Short nape locks may start above the head joint. Check the whole
    # strip for the lower end, including braids curving over a shoulder.
    rear = forward < 0 and xyz[indices, 1].min() < head[1] + .06
    kind = ('cape' if lane == 3 else 'tail' if rear and person.i in TAIL else 'nape' if rear
            else 'crown' if lane == 1 else 'temple' if height > .06 or forward < .055
            else 'moustache' if height > 0 else 'beard')
    joints, weights = a['JOINTS_0'][indices], a['WEIGHTS_0'][indices]
    check(joints.max() < len(names), 'Unknown joint at vertex', int(indices[0]))
    used = {names[j] for j in np.unique(joints[weights > 0])}
    allowed = {'spine_05'} if kind == 'cape' else {'head'}
    # Nape cards and braids inherit body weights as the shoulders turn.
    if person.i in NAPE | TAIL and kind not in ('beard', 'moustache'):
        allowed.add('head')
        allowed.update(n for n in names if n.startswith(('neck_', 'spine_', 'clavicle_', 'upperarm_')))
    check(used <= allowed, 'Unexpected influences for', kind, int(indices[0]), used - allowed)
    dye = a['COLOR_0'][indices, :3]
    check(dye.max() > 0, 'Uncoloured card at vertex', int(indices[0]))
    uv_tri = a['TEXCOORD_0'][faces]
    determinant = np.linalg.det(uv_tri[:, 1:] - uv_tri[:, :1])
    check(np.all(abs(determinant) > 1.e-10), 'Collapsed card UV at vertex', int(indices[0]))
    check(np.all(np.sign(determinant) == np.sign(determinant[0])),
          'Reversed UV winding at vertex', int(indices[0]))
    tri = xyz[faces] * 1000
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    check(np.all(length(cross) > 1.e-6), 'Degenerate card at vertex', int(indices[0]))
    face_normals = unit(cross)
    backwards = dot(face_normals, a['NORMAL'][faces].mean(axis=1)) < 0
    centres = np.array([xyz[r].mean(axis=0) for r in rows]) * 1000
    axis = np.diff(centres, axis=0)
    steps = length(axis)
    turn = np.degrees(np.arccos(dot(unit(axis[:-1]), unit(axis[1:])).clip(-1, 1)))
    # Judge attachment only at the base. The far end of a whisker can bend
    # and leave the chin deliberately, as can the hanging straw on the cape.
    gap = abs(gaps[root]).min()
    clearances = np.array([gaps[r].min() for r in rows])
    hidden = np.array([gaps[r].max() < -10 for r in rows])
    warnings = []
    if clearances[:2].min() > 4:
        warnings.append('floating-root')
    if kind in ('temple', 'crown') and clearances.max() > 12:
        warnings.append('scalp-gap')
    if np.max(gaps[indices]) < -.25:
        warnings.append('buried')
    elif hidden.mean() > .4:
        warnings.append('clipping')
    if steps.max() > (45 if kind == 'cape' else 20) and steps.max() > 2.5 * np.median(steps):
        warnings.append('stretched')
    if turn.max(initial=0) > 125 or backwards.any():
        warnings.append('fold')
    return dict(first_vertex=int(indices[0]), kind=kind, lane=lane, triangles=len(tri),
                joints=sorted(used), max_influences=int((weights > 0).sum(axis=1).max()),
                root_mm=round(float(gap), 3), max_gap_mm=round(float(clearances.max(initial=0)), 3),
                max_gap_row=int(clearances.argmax()), max_step_row=int(steps.argmax()),
                hidden_rows=int(hidden.sum()), rows=len(rows),
                min_signed_mm=round(float(gaps[indices].min()), 3),
                dye_mean_rgb=np.round(dye.mean(axis=0), 5).tolist(),
                alpha_coverage=round(coverage[lane], 4),
                arc_mm=round(float(steps.sum()), 2), step_mm=round(float(steps.max()), 2),
                turn_deg=round(float(turn.max(initial=0)), 1),
                reversed_normals=int(backwards.sum()), warnings=warnings)


def inspect(person, folder):
    glb = GLB(folder / (person.stem + '.glb'))
    doc = glb.doc
    body, = [m for m in doc['meshes'] if m['name'] == person.stem + '_Body']
    parts = [m for m in doc['meshes'] if m['name'].endswith('_Fibres')]
    if not parts:
        return []
    mesh, = parts
    node, = [n for n in doc['nodes'] if n.get('mesh') == doc['meshes'].index(mesh)]
    check(node.get('skin') == 0, 'Missing card skin')
    skin = doc['skins'][0]
    names = [doc['nodes'][j]['name'] for j in skin['joints']]
    bind = glb.array(skin['inverseBindMatrices'])[names.index('head')].reshape(4, 4).T
    head = np.linalg.inv(bind)[:3, 3]
    prim, = mesh['primitives']
    coverage = glb.atlas(doc['materials'][prim['material']])
    a = {k:glb.array(i) for k, i in prim['attributes'].items()}
    xyz = a['POSITION']
    check(all(len(attr) == len(xyz) and np.isfinite(attr).all() for attr in a.values()),
          'Invalid card attributes')
    normals, tangents = a['NORMAL'], a['TANGENT']
    check(np.allclose(length(normals), 1., atol=1.e-5)
          and np.allclose(length(tangents[:, :3]), 1., atol=1.e-5)
          and np.all(abs(tangents[:, 3]) == 1.)
          and np.all(abs(dot(normals, tangents[:, :3])) < 1.e-4), 'Bad tangent frame')
    colour, weights = a['COLOR_0'], a['WEIGHTS_0']
    check(colour.min() >= 0 and colour.max() <= 1 and colour[:, :3].max() > 0
          and (colour.shape[1] == 3 or colour[:, 3].min() > 0)
          and np.ptp(colour[:, :3], axis=0).max() > 0, 'Missing or invalid vertex dye')
    check(weights.shape == a['JOINTS_0'].shape == (len(xyz), 4)
          and 'WEIGHTS_1' not in a and 'JOINTS_1' not in a
          and weights.min() >= 0 and np.allclose(weights.sum(axis=1), 1., atol=1.e-6),
          'Invalid weights')
    faces = glb.array(prim['indices']).reshape(-1, 3)
    check(prim.get('mode', 4) == 4 and len(np.unique(faces)) == len(xyz)
          and faces.max() < len(xyz), 'Bad card indices')
    body_faces = np.vstack([glb.array(p['attributes']['POSITION'])[glb.array(p['indices']).reshape(-1, 3)]
                            for p in body['primitives']])
    gaps = proximity(xyz, body_faces)
    edge = faces.ravel(), np.roll(faces, 1, axis=1).ravel()
    graph = csr_matrix((np.ones(faces.size), edge), shape=(len(xyz),)*2)
    count, labels = connected_components(graph, directed=False)
    return [inspect_card(np.flatnonzero(labels == i), faces[labels[faces[:, 0]] == i],
                         a, gaps, names, head, coverage, person) for i in range(count)]


def summary(cards):
    kinds = Counter(c['kind'] for c in cards)
    flags = Counter(w for c in cards for w in c['warnings'])
    return dict(cards=len(cards), kinds=dict(kinds), triangles=sum(c['triangles'] for c in cards),
                hair_cards=len(cards) - kinds['cape'],
                reversed_normals=sum(c['reversed_normals'] for c in cards),
                max_influences=max((c['max_influences'] for c in cards), default=0),
                max_root_mm=max((c['root_mm'] for c in cards), default=0),
                max_gap_mm=max((c['max_gap_mm'] for c in cards), default=0),
                max_scalp_gap_mm=max((c['max_gap_mm'] for c in cards
                                      if c['kind'] in ('temple', 'crown')), default=0),
                warnings=dict(flags))


def record(results, folder):
    """Compact reproducible report for the full set, excluding cape fringe."""
    check(len(results) == 24 and folder.resolve() == (STAGE/'GLB').resolve(),
          'Use --report with all 24 staged residents')
    entries = []
    for name, data in results.items():
        cards = [c for c in data['details'] if c['kind'] != 'cape']
        check(cards,'No hair on',name)
        stats = summary(cards)
        entries.append(dict(asset=name, sha256=checksum(folder / (name + '.glb')),
                            strips=stats['cards'],triangles=stats['triangles'],
                            max_root_mm=stats['max_root_mm'],max_gap_mm=stats['max_gap_mm'],
                            reversed_normals=stats['reversed_normals'],
                            max_influences=stats['max_influences'],warnings=stats['warnings']))
    report = dict(space='GLB bind pose',excluded='Rain cape fringe',
                  strips=sum(e['strips'] for e in entries),triangles=sum(e['triangles'] for e in entries),
                  residents=entries)
    (ART / 'hair.json').write_text(json.dumps(report,indent=2)+'\n', encoding='utf8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, default=STAGE / 'GLB')
    parser.add_argument('--ids', nargs='+', type=int, choices=range(1, 25), default=range(1, 25))
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--report', action='store_true',help='Save resident hair measurements in hair.json')
    args = parser.parse_args()
    results, errors, all_cards = {}, {}, []
    for i in dict.fromkeys(args.ids):
        p = PEOPLE[i-1]
        try:
            cards = inspect(p, args.folder)
        except (ValueError, KeyError, IndexError, OSError, struct.error) as exc:
            errors[p.stem] = str(exc)
            continue
        all_cards.extend(cards)
        results[p.stem] = dict(**summary(cards), details=cards)
    total = summary(all_cards)
    if args.json:
        print(json.dumps(dict(total=total, residents=results, errors=errors), indent=2))
    else:
        for key, row in results.items():
            print(key, row['kinds'] or 'no cards', 'max root/gap mm', row['max_root_mm'],
                  row['max_gap_mm'], row['warnings'] or '')
        print('Total', total)
        for key, error in errors.items():
            print('FAIL', key, error)
    if errors:
        raise SystemExit(1)
    if args.report:
        record(results, args.folder)


if __name__ == '__main__':
    main()
