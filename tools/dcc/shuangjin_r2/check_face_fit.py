"""Inspect the final GLB at rest and at full blink, including both oblique views.

    python -B tools/dcc/shuangjin_r2/check_face_fit.py --ids 07 13 17 24
    python -B tools/dcc/shuangjin_r2/check_face_fit.py --folder DIR --out FILE.json --pitch 0.1

This is a diagnostic, not a symmetry score. Measure the opaque globe that shows
through a full blink and the mouth lining in front of the lips. A fraction of a
square millimetre at the canthus and the orchard seller's parted smile need a
visual reading. Exclude facial hair, lashes, the wet film and the tear ducts so
that a painted cover cannot hide a bad join. No Blender or working caches.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import check_gltf
import core
import face_chart as fc

BLINK = {'eyeBlinkRight', 'eyeBlinkLeft'}


def surfaces(path):
    """Read only the body, opaque eyes and mouth, in the same frame as the studio."""
    doc, buf = check_gltf.load(path)
    report = check_gltf.Report()
    get = lambda k: check_gltf.accessor(doc, buf, k, report)
    out = {'Body': [], 'Eyes': [], 'Mouth': []}
    for mesh in doc['meshes']:
        part = mesh['name'].rsplit('_', 1)[-1]
        if part not in out:
            continue
        names = mesh.get('extras', {}).get('targetNames', [])
        for prim in mesh['primitives']:
            material = doc['materials'][prim['material']]['name']
            if part == 'Eyes' and not material.endswith('_Eye'):
                continue
            if part == 'Body' and material.endswith(('_HairCard', '_Jewelry')):
                continue
            attrs = prim['attributes']
            v = get(attrs['POSITION']).astype('d')
            tri = get(prim['indices']).reshape(-1, 3).astype('i8')
            blink = np.zeros_like(v)
            closed = []
            for name, target in zip(names, prim.get('targets', [])):
                if 'blink' in name.lower():
                    blink += get(target['POSITION'])
                    closed.append(name)
            if part == 'Eyes' or material.endswith(('_Face', '_Body')):
                if len(closed) != 2 or set(closed) != BLINK:
                    raise ValueError(f'{path.name}: missing or duplicated blink shapes on {material}')
            # Atlas quadrants are named in face_maps. GLB has V down.
            label = np.full(len(tri), 'skin', dtype='U7')
            if part != 'Body':
                uv = get(attrs['TEXCOORD_0'])[tri]
                u, t = uv.mean(axis=1).T
                if part == 'Eyes':
                    label = np.where(t > .5, 'iris', 'sclera')
                    corner = (abs(u-.5) < .04) & (abs(t-.5) < .04)
                    label[corner | (np.ptp(uv, axis=1).max(axis=1) < 1e-6)] = 'tear'
                else:
                    label = np.where(t < .5, np.where(u < .5, 'teeth', 'gum'), np.where(u < .5, 'tongue', 'lining'))
            def world(q):
                return np.column_stack((q[:, 0], -q[:, 2], q[:, 1]))
            out[part].append((world(v), world(v+blink), tri, label))
    if report.errors or not all(out.values()):
        raise ValueError(f'{path.name}: incomplete face {report.errors[:3]}')
    return out


def depth(points, tri, lower, shape):
    """Perspective-correct first surface, with the triangle hit at each sample."""
    q = points[tri]
    xy = q[:, :, :2] - lower
    inside = (xy.min(1) < shape[::-1]).all(1) & (xy.max(1) >= 0.).all(1) & (q[:, :, 2] > 0.).all(1)
    ids = np.flatnonzero(inside)
    z = np.full(shape, np.inf)
    owner = np.full(shape, -1, 'i')
    for j, r, c, w in fc.raster(xy[ids], shape):
        k = ids[j]
        d = 1./(w/q[k, :, 2]).sum(1)
        np.minimum.at(z, (r, c), d)
        wins = d <= z[r, c] + 1.e-10
        owner[r[wins], c[wins]] = k[wins]
    return z, owner


def visible(parts, part, project, pitch, blink=False):
    """Projected area in mm² at the hit depth, including objects behind a cut."""
    surfaces = parts[part]
    v = np.concatenate([project(s[blink]) for s in surfaces])
    offsets = np.cumsum([0] + [len(s[0]) for s in surfaces])
    faces = np.concatenate([s[2] + off for s, off in zip(surfaces, offsets)])
    labels = np.concatenate([s[3] for s in surfaces])
    # A tear wedge can sit ahead of the globe. It must not win a sample
    # and then disappear when the report filters by material.
    keep = labels != 'tear'
    faces, labels = faces[keep], labels[keep]
    low = np.floor(v[:, :2].min(0) - .5).astype(int)
    high = np.ceil(v[:, :2].max(0) + .5).astype(int)
    shape = tuple((high-low+1)[::-1])
    z, which = depth(v, faces, low, shape)
    skin = np.full(shape, np.inf)
    for surface in parts['Body']:
        other, _ = depth(project(surface[blink]), surface[2], low, shape)
        np.minimum(skin, other, out=skin)
    seen = (which >= 0) & (z + 1.e-7 < skin)
    kinds = labels[which[seen]]
    area = (pitch*z[seen]/2.)**2
    return {str(name): round(float(area[kinds == name].sum()), 4) for name in np.unique(kinds)}


def inspect(path, pitch):
    parts = surfaces(path)
    # Fix the camera for both states. The eye midpoint is stable through a blink.
    eye = np.vstack([s[0] for s in parts['Eyes']])
    target = (np.min(eye, 0) + np.max(eye, 0))*.5
    result = {}
    for angle in (0, -31, 31):
        a = np.radians(angle)
        axes = np.array(((np.cos(a), np.sin(a), 0.), (0., 0., -1.), (-np.sin(a), np.cos(a), 0.)))

        def project(v):
            q = (v-target) @ axes.T + (0., 0., 2.)
            q[:, :2] *= 2000./(pitch*q[:, 2:])
            return q

        result[str(angle)] = dict(mouth=visible(parts, 'Mouth', project, pitch),
                                  blink=visible(parts, 'Eyes', project, pitch, True))
    return dict(asset=path.stem, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), mm2=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, default=core.STAGE/'GLB')
    parser.add_argument('--ids', type=int, nargs='+', choices=range(1, 26))
    parser.add_argument('--pitch', type=float, default=.2, help='mm between rays at the 2 m plane')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if not .05 <= args.pitch <= 1.:
        parser.error('Use a pitch between 0.05 and 1 mm')
    paths = {int(f.name.split('_')[2]): f for f in args.folder.glob('SK_SJ2_*.glb')}
    ids = sorted(set(args.ids or paths))
    if not ids or set(ids) - paths.keys():
        parser.error('Missing GLBs in the requested directory')
    rows = []
    for i in ids:
        row = inspect(paths[i], args.pitch)
        views = row['mm2'].values()
        lining = max(v['mouth'].get('lining', 0.) for v in views)
        blink = max(sum(v['blink'].values()) for v in views)
        print(f"{row['asset']}: peak lining {lining:.3f} mm², peak globe at blink {blink:.3f} mm²", flush=True)
        rows.append(row)
    if args.out:
        args.out.write_text(json.dumps(dict(pitch_mm=args.pitch, residents=rows), indent=1)+'\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
