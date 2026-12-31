"""Prove a patched FBX file against the delivered one and the design, without the code that wrote it (cloth_rig.py)."""
import sys

import numpy as np

import cloth_rig as rig
import person as people
import things_fbx as fbx


def scene_of(path):
    top = {n[0]: n for n in fbx.tree(path)}
    by = {n[1][0]: n for n in top['Objects'][2]}
    return by, [c[1][1:3] for c in top['Connections'][2]]


def skin_of(path):
    """{mesh: (points, {joint: (indexes, weights)})}, {joint: (parent, rest)}"""
    by, pairs = scene_of(path)
    called = lambda k: fbx._called(by[k][1][1])
    kind = lambda k: (by[k][0], by[k][1][2].decode()) if k in by else ('', '')
    up = {a: b for a, b in pairs if kind(a)[0] in ('Deformer', 'Geometry') or kind(a) == ('Model', 'LimbNode') and kind(b)[0] == 'Model'}
    link = {b: a for a, b in pairs if kind(b) == ('Deformer', 'Cluster')}
    meshes, joints = {}, {}
    for k, n in by.items():
        if kind(k) == ('Geometry', 'Mesh'):
            meshes[called(k)] = fbx._one(n[2], 'Vertices').reshape(-1, 3), {}
        if kind(k) == ('Model', 'LimbNode'):
            joints[called(k)] = [called(up[k]) if up.get(k) in by else '', None]
    for k, n in by.items():
        if kind(k) == ('Deformer', 'Cluster'):
            rows, name = {c[0]: c[1] for c in n[2]}, called(link[k])
            joints[name][1] = rows['TransformLink'][0].reshape(4, 4).T
            if 'Indexes' in rows:
                meshes[called(up[up[k]])][1][name] = rows['Indexes'][0], rows['Weights'][0]
    return meshes, joints


def same_but_skin(before, after):
    """Every record of the delivered file that is no cluster, bind pose or count stands unchanged in the patched one."""
    def bodies(path):
        out = {}
        for n in rig.load(path)[1]:
            for one in (n.inside if n.name == b'Objects' else [n]):
                if n.name == b'Objects' and (one.name == b'Pose' or one.name == b'Deformer' and one.values()[2] == b'Cluster'):
                    continue
                if n.name in (b'Definitions', b'Connections'):
                    continue
                parts = []
                one.write(0, parts)
                out[one.name, one.values()[0] if n.name == b'Objects' else 0] = b''.join(parts)
        return out
    old, new = bodies(before), bodies(after)
    return [k for k in old if old[k] != new.get(k)], [k for k in new if k not in old]


def faults(i):
    person = people.Person(i, cloth=False)
    design, wrong = rig.read_design(i, person), []
    names = [*design['known'], *design['names']]
    for level in fbx.LEVELS:
        before, after = fbx.STAGE / level / f'{person.stem}.fbx', rig.OUT / level / f'{person.stem}.fbx'
        changed, new = same_but_skin(before, after)
        if changed or len(new) != 2 * len(design['names']) or {k[0] for k in new} != {b'Model', b'NodeAttribute'}:
            wrong.append(f'{person.stem} {level}: {len(changed)} records changed, {len(new)} new ones')
        (old, _), (now, joints) = skin_of(before), skin_of(after)
        for name, parent, at in zip(design['names'], design['parents'], design['at']):
            if joints[name][0] != parent or joints[name][1] is not None and np.abs(joints[name][1][:3, 3] - rig.UPRIGHT[:3, :3] @ (100. * at)).max() > 1e-6:
                wrong.append(f'{person.stem} {level}: {name} hangs or rests elsewhere')
        for mesh, (v, clusters) in now.items():
            part, table = mesh.removeprefix(f'{person.stem}_').split('.')[0], {n: k for k, n in enumerate(names)}
            dense, plain = np.zeros((len(v), len(names)), 'f4'), np.zeros((len(v), len(names)), 'f4')
            for into, of in ((dense, clusters), (plain, old[mesh][1])):
                for name, (index, weight) in of.items():
                    np.add.at(into[:, table[name]], index, weight)
            count, carried = (dense > 0).sum(1), plain[:, :len(design['known'])].copy()
            together = np.zeros_like(carried)
            np.add.at(together.T, design['above'], dense.T)
            if count.max() > rig.SPLIT or np.abs(together - carried).max() > 1e-6:
                wrong.append(f'{person.stem} {level} {part}: up to {count.max()} joints a point, a joint carries {np.abs(together - carried).max():.7f} more or less')
            differs = np.flatnonzero(np.abs(dense - plain).max(1) > 1e-6)
            if part not in design['weights']:
                if len(differs):
                    wrong.append(f'{person.stem} {level} {part}: {len(differs)} points changed that the design does not name')
                continue
            which, ids, w = design['weights'][part]
            if level == 'FBX':
                want = plain.copy()
                want[which] = 0.
                np.add.at(want, (np.repeat(which, ids.shape[1]), ids.ravel()), w.ravel())
                if np.abs(want - dense).max() > 1e-6:
                    wrong.append(f'{person.stem} {level} {part}: weights differ from the design by {np.abs(want - dense).max():.4f}')
            elif not len(differs):
                wrong.append(f'{person.stem} {level} {part}: nothing hangs on the cloth joints')
            print(f'{person.stem} {level} {part}: {len(differs)} of {len(v)} points divided, {count.max()} joints at most, '
                  f'delivered share off by {np.abs(together - carried).max():.1e}')
    return wrong


if __name__ == '__main__':
    bad = [f for i in map(int, sys.argv[1:] or rig.designed()) for f in faults(i)]
    print(*bad, sep='\n')
    raise SystemExit(bool(bad))
