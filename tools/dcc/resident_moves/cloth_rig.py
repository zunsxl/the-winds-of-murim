"""Give the delivered FBX files the cloth joints and weights of a design file (CLOTH.md). Needs NumPy and SciPy, no Blender, no Unreal.

    python tools/dcc/resident_moves/cloth_rig.py [--ids 5]          # Saved/ResidentMoves/rigged/<LEVEL>/SK_SJ2_NN_Key.fbx

The delivered files stay as they are. A patched file holds the same bytes except for the new joints, the weights of the points that
the design names, and the lengths and counts that follow from them. Points, faces, normals, UVs, dyes and face shapes are copied
unread. Every cloth joint hangs on a delivered one and takes over a share of what that carried, so with the cloth joints at rest every
point is where the delivered rig has it, in every pose. The patched files are scratch: whoever needs them makes them again from the delivered FBX and the design.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import person as people  # noqa: E402
import things_fbx as fbx  # noqa: E402

ROOT = HERE.parents[2]
DESIGN = ROOT / 'Staging/Characters/Residents/Cloth'
OUT = ROOT / 'Saved/ResidentMoves/rigged'
RECIPE = 'cloth-rig-4'              # part of the stamp. Raise it when the same design gives another file
FIRST_ID = 1_900_000_000            # the delivered identities lie below
CHECKED = set()                     # stems whose files were found current in this run
MOST, SPLIT = 160, 8                # cloth joints a person, and joints a point
ALL = 255                          # joints of a mesh, with the delivered ones
SAME = 1e-6                         # what a delivered joint and its cloth joints may carry more or less than it did alone
UPRIGHT = np.array(((1., 0., 0., 0.), (0., 0., 1., 0.), (0., -1., 0., 0.), (0., 0., 0., 1.)))     # the armature lies on its back in the file


# The file, byte for byte -------------------------------------------------------------------------------------------------------

class Node:
    """One record with its values as they stand in the file."""
    __slots__ = ('name', 'count', 'body', 'inside', 'closed')

    def __init__(self, name, count, body, inside, closed):
        self.name, self.count, self.body, self.inside, self.closed = name, count, body, inside, closed

    def values(self):
        return fbx._node(self.alone(), 0, False)[0][1]

    def alone(self):
        return struct.pack('<IIIB', 13 + len(self.name) + len(self.body), self.count, len(self.body), len(self.name)) + self.name + self.body

    def size(self):
        return 13 + len(self.name) + len(self.body) + sum(n.size() for n in self.inside) + 13 * self.closed

    def write(self, at, out):
        out += [struct.pack('<IIIB', at + self.size(), self.count, len(self.body), len(self.name)), self.name, self.body]
        at += 13 + len(self.name) + len(self.body)
        for n in self.inside:
            n.write(at, out)
            at += n.size()
        if self.closed:
            out.append(bytes(13))

    def one(self, name):
        found, = [n for n in self.inside if n.name == name]
        return found


def record(name, values, inside=(), closed=None):
    """A new record. One without values and without records in it is closed as well."""
    return Node(name, len(values), b''.join(map(fbx._value, values)), list(inside), bool(inside) or not values if closed is None else closed)


def parse(data, at, end):
    out = []
    while at < end:
        stop, count, size, name = struct.unpack_from('<IIIB', data, at)
        if not stop:
            return out, at + 13, True
        body = at + 13 + name
        inside, _, closed = parse(data, body + size, stop)
        out.append(Node(data[at + 13:body], count, data[body:body + size], inside, closed))
        at = stop
    return out, at, False


def load(path):
    """(head, records, foot) of a binary FBX file."""
    data = Path(path).read_bytes()
    if data[:18] != b'Kaydara FBX Binary' or struct.unpack_from('<I', data, 23)[0] != 7400:
        raise ValueError(f'{path} is no binary FBX 7.4 file')
    nodes, at, _ = parse(data, 27, len(data))
    return data[:27], nodes, data[at:]


def dump(head, nodes, foot):
    out, at = [head], len(head)
    for n in nodes:
        n.write(at, out)
        at += n.size()
    whole = b''.join(out) + bytes(13)
    # The foot is an identity, four zeros, then padding to sixteen, and the rest.
    return whole + foot[:20] + bytes(-(len(whole) + 20) % 16 or 16) + foot[-140:]


# The design ----------------------------------------------------------------------------------------------------------------------

def design_file(i):
    return DESIGN / f'{i:02d}.npz'


def read_design(i, person):
    """The design, checked against the delivered rig."""
    with np.load(design_file(i)) as data:
        rows = {k: data[k] for k in data.files}
    with np.load(people.PEOPLE / f'{i:02d}.npz') as data:       # the delivered joints, whatever person.py adds to them
        known = [str(n) for n in data['joints']]
    names, parents, at = read_joints(rows, known, person.stem)
    above = np.r_[np.arange(len(known)), [known.index(n) for n in parents]]
    weights = {part: read_weights(rows, part, q, above, len(known), person.stem) for part, q in person.parts.items() if f'{part}_which' in rows}
    if lost := {k.rsplit('_', 1)[0] for k in rows if k.endswith('_which')} - set(weights):
        raise ValueError(f'{person.stem} has no parts {sorted(lost)}')
    return dict(names=names, parents=parents, at=at, known=known, above=above, weights=weights)


def read_joints(rows, known, stem):
    names, parents, at = [str(n) for n in rows['joints']], [str(n) for n in rows['parents']], rows['at'].astype('d')
    if not 0 < len(set(names)) == len(names) <= MOST or set(names) & set(known) or not all(n.startswith('cloth_') for n in names):
        raise ValueError(f'{stem}: bad names of cloth joints')
    if len(known) + len(names) > ALL:
        raise ValueError(f'{stem}: {len(known) + len(names)} joints, and a mesh may have {ALL}')
    if lost := set(parents) - set(known):
        raise ValueError(f'{stem}: {sorted(lost)} are no joints to hang on')
    if at.shape != (len(names), 3) or not np.isfinite(at).all():
        raise ValueError(f'{stem}: bad places of cloth joints')
    return names, parents, at


def read_weights(rows, part, q, above, known, stem):
    """(points, joints, weights) of one part. above: the delivered joint that each joint is or hangs on."""
    which, ids, w = rows[f'{part}_which'].astype('i8'), rows[f'{part}_ids'].astype('i8'), rows[f'{part}_w'].astype('d')
    if len(np.unique(which)) != len(which) or not np.isin(which, np.arange(len(q.v))).all():
        raise ValueError(f'{stem} {part}: names points twice or points that are not there')
    if ids.shape != (len(which), SPLIT) or w.shape != ids.shape or not np.isin(ids, np.arange(len(above))).all() or w.min(initial=0.) < 0.:
        raise ValueError(f'{stem} {part}: bad weights')
    if np.abs(dense(above[ids], w, known) - dense(q.ids[which], q.w[which], known)).max(initial=0.) > SAME:
        raise ValueError(f'{stem} {part}: a joint and its cloth joints carry another share than the joint did')
    return which, ids, w


def dense(ids, w, joints):
    """One column per joint."""
    out = np.zeros((len(ids), joints))
    np.add.at(out, (np.repeat(np.arange(len(ids)), ids.shape[1]), ids.ravel()), w.ravel())
    return out


def divided(own, given, above):
    """Weights (joints, shares) of points with the delivered weights `own`, divided among the cloth joints as in the rows `given`, both
    with one column per joint. Where a point has more than SPLIT, the smallest shares go back to the joint they came from."""
    known = own.shape[1]
    whole = np.zeros_like(own)
    np.add.at(whole.T, above, given.T)
    out = np.zeros_like(given)
    has = whole > 0.
    out[:, :known] = np.where(has, 0., own)                 # what the pattern does not know stays undivided
    out += given / np.where(has, whole, 1.)[:, above] * np.where(has, own, 0.)[:, above]
    for row in np.flatnonzero((out > 0.).sum(1) > SPLIT):
        while (n := np.flatnonzero(out[row] > 0.)).size > SPLIT:
            cells = n[n >= known]
            least = cells[out[row, cells].argmin()]
            out[row, above[least]] += out[row, least]
            out[row, least] = 0.
    ids = np.argsort(-out, axis=1, kind='stable')[:, :SPLIT]
    return ids, np.take_along_axis(out, ids, 1)


def spread(person, design, level, path):
    """{part: (points, joints, weights)} for one detail level. For a reduced mesh, points is {place: row of the nearest point of the full one}."""
    from scipy.spatial import cKDTree
    out = {}
    if not design['weights']:
        return out
    full, here = fbx.delivered(person.stem, 'FBX'), None if level == 'FBX' else fbx.read(path)
    for part, (which, ids, w) in design['weights'].items():
        if level == 'FBX':
            out[part] = which, ids, w
            continue
        q = person.parts[part]
        row = np.full(len(q.v), -1)
        row[which] = np.arange(len(which))
        tree = cKDTree(q.v * (100., -100., 100.))
        gather = {}                                         # place of a point of this level: row of the design, or -1
        for slot, c in here.items():
            mine = np.char.startswith(c.mesh.astype(str), f'{person.stem}_{part}')
            if not mine.any() or slot not in full:
                continue
            old = full[slot]
            there = np.char.startswith(old.mesh.astype(str), f'{person.stem}_{part}')
            source = tree.query(old.rest[there])[1]
            nearest = nearest_of(old.rest[there], old.detail[there] - old.main[there], c.rest[mine], c.detail[mine] - c.main[mine], part == 'Garments')
            rows = row[source[nearest]]
            for place, r in zip(map(tuple, np.round(c.rest[mine], 4)), rows):
                if gather.get(place, -1) < 0:               # both sides of a UV seam are one point of the file
                    gather[place] = r
        out[part] = gather, ids, w
    return out


def nearest_of(old, old_chart, rest, chart, by_piece):
    """For each point the nearest of the full mesh, on clothes of the same piece, which its chart tells (things_surface.py)."""
    from scipy.spatial import cKDTree
    out = cKDTree(old).query(rest)[1]
    if by_piece:
        rows, of = np.unique(np.concatenate((np.round(old_chart, 2), np.round(chart, 2))), axis=0, return_inverse=True)
        of = of.reshape(-1)
        for k in np.unique(of[len(old):]):
            here, there = np.flatnonzero(of[len(old):] == k), np.flatnonzero(of[:len(old)] == k)
            if len(there):
                out[here] = there[cKDTree(old[there]).query(rest[here])[1]]
    return out


# Patching ------------------------------------------------------------------------------------------------------------------------

def euler(r):
    """Degrees about x, y, z in FBX's usual order."""
    y = np.arcsin(np.clip(-r[2, 0], -1., 1.))
    if abs(r[2, 0]) < .9999999:
        return np.degrees((np.arctan2(r[2, 1], r[2, 2]), y, np.arctan2(r[1, 0], r[0, 0])))
    return np.degrees((np.arctan2(-r[1, 2], r[1, 1]), y, 0.))


def matrix(node):
    return node.values()[0].reshape(4, 4).T


def flat(m):
    return np.ascontiguousarray(m.T, '<f8').reshape(-1)


class Scene:
    """The records of a file by identity, and who hangs on whom."""

    def __init__(self, nodes):
        self.top = {n.name: n for n in nodes}
        self.objects, self.links = self.top[b'Objects'].inside, self.top[b'Connections'].inside
        self.by = {n.values()[0]: n for n in self.objects}
        self.kind = {k: (n.name, fbx._called(n.values()[1]), n.values()[2]) for k, n in self.by.items()}
        self.pairs = [n.values()[1:3] for n in self.links]
        self.joint = {name: k for k, (kind, name, sub) in self.kind.items() if kind == b'Model' and sub == b'LimbNode'}
        self.next = FIRST_ID
        if max(self.by) >= FIRST_ID:
            raise ValueError('An identity of the file is not free')

    def new(self, node_of):
        self.next += 1
        node = node_of(fbx.Long(self.next))
        self.objects.append(node)
        return fbx.Long(self.next)

    def link(self, child, parent):
        self.links.append(record(b'C', ['OO', fbx.Long(child), fbx.Long(parent)]))

    def under(self, parent, kind, sub):
        return [a for a, b in self.pairs if b == parent and a in self.kind and (self.kind[a][0], self.kind[a][2]) == (kind, sub)]


def add_joints(scene, design):
    """The new joints: where they rest, on what they hang, and their part in every bind pose. Returns {name: (identity, rest)}."""
    rests = {}
    for a, b in scene.pairs:                                 # a cluster keeps the bind pose of its joint
        if b in scene.kind and scene.kind[b][2] == b'Cluster' and scene.kind.get(a, ('',))[0] == b'Model':
            rests.setdefault(scene.kind[a][1], matrix(scene.by[b].one(b'TransformLink')))
    out = {}
    for name, parent, at in zip(design['names'], design['parents'], design['at']):
        rest = UPRIGHT.copy()
        rest[:3, 3] = UPRIGHT[:3, :3] @ (100. * at)
        own = np.linalg.inv(rests[parent]) @ rest
        turn = euler(own[:3, :3])
        place = [('Lcl Translation', *map(float, own[:3, 3])), ('Lcl Rotation', *map(float, turn))]
        rows = [record(b'P', [k, k, '', 'A', *v]) for k, *v in place]
        rows += [record(b'P', ['DefaultAttributeIndex', 'int', 'Integer', '', 0]), record(b'P', ['InheritType', 'enum', '', '', 1])]
        called = lambda kind, name=name: f'{name}\0\1{kind}'
        model = scene.new(lambda k: record(b'Model', [k, called('Model'), 'LimbNode'], [
            record(b'Version', [232]), record(b'Properties70', [], rows), record(b'MultiLayer', [0]), record(b'MultiTake', [0]),
            record(b'Shading', [True]), record(b'Culling', ['CullingOff'])]))
        look = scene.new(lambda k: record(b'NodeAttribute', [k, called('NodeAttribute'), 'LimbNode'], [
            record(b'TypeFlags', ['Skeleton']), record(b'Properties70', [], [record(b'P', ['Size', 'double', 'Number', '', 100.])])]))
        scene.link(model, scene.joint[parent])
        scene.link(look, model)
        out[name] = model, rest
    for pose in (n for n in scene.objects if n.name == b'Pose'):
        listed = [n for n in pose.inside if n.name == b'PoseNode']
        if len(listed) > len(scene.joint):
            pose.inside += [record(b'PoseNode', [], [record(b'Node', [k]), record(b'Matrix', [flat(m)])]) for k, m in out.values()]
            swap(pose, b'NbPoseNodes', record(b'NbPoseNodes', [len(listed) + len(out)]))
    return out


def swap(node, name, new):
    at, = [k for k, n in enumerate(node.inside) if n.name == name]
    node.inside[at] = new


def clusters_of(scene, mesh):
    skin, = scene.under(mesh, b'Deformer', b'Skin')
    return skin, {scene.kind[c][1]: scene.by[c] for c in scene.under(skin, b'Deformer', b'Cluster')}


def weights_of(scene, mesh, points, known):
    """The delivered weights, one column per joint, each point summing to 1."""
    out = np.zeros((points, len(known)))
    for name, cluster in clusters_of(scene, mesh)[1].items():
        rows = {n.name: n for n in cluster.inside}
        if b'Indexes' in rows:
            out[rows[b'Indexes'].values()[0], known.index(name)] = rows[b'Weights'].values()[0]
    return out


def reweight(scene, mesh, which, ids, w, names, joints):
    """Take the points `which` of one mesh out of all its clusters and give them their new weights."""
    skin, clusters = clusters_of(scene, mesh)
    placed = np.linalg.inv(next(iter(clusters.values())).one(b'TransformLink').values()[0].reshape(4, 4).T)
    mesh_at = np.linalg.inv(placed) @ matrix(next(iter(clusters.values())).one(b'Transform'))
    chosen = np.unique(which)
    row, column = np.nonzero(w > 0.)
    points, to, share = which[row], ids[row, column], w[row, column]
    for k in np.unique(np.r_[to, np.arange(len(names))]):
        name, mine = names[k], to == k
        cluster = clusters.get(name)
        if cluster is None:
            if not mine.any():
                continue
            model, rest = joints[name]
            number = scene.new(lambda n, name=name, rest=rest: record(b'Deformer', [n, f'{name}\0\1SubDeformer', 'Cluster'], [
                record(b'Version', [100]), record(b'UserData', ['', '']), record(b'Transform', [flat(np.linalg.inv(rest) @ mesh_at)]),
                record(b'TransformLink', [flat(rest)]), record(b'TransformAssociateModel', [flat(UPRIGHT)])]))
            scene.link(number, skin)
            scene.link(model, number)
            cluster = scene.objects[-1]
        old = {n.name: n for n in cluster.inside}
        i, v = (old[t].values()[0] if t in old else np.zeros(0, d) for t, d in ((b'Indexes', '<i4'), (b'Weights', '<f8')))
        stay = ~np.isin(i, chosen)
        if stay.all() and not mine.any():
            continue                                        # not a byte of this one changes
        i, v = np.r_[i[stay], points[mine]], np.r_[v[stay], share[mine]]
        order = np.argsort(i, kind='stable')
        cluster.inside = [n for n in cluster.inside if n.name not in (b'Indexes', b'Weights')]
        if len(i):
            at, = [k for k, n in enumerate(cluster.inside) if n.name == b'Transform']
            cluster.inside[at:at] = [record(b'Indexes', [i[order].astype('<i4')]), record(b'Weights', [v[order].astype('<f8')])]


def recount(scene):
    """The counts at the head of the file."""
    counts = {}
    for n in scene.objects:
        counts[n.name] = counts.get(n.name, 0) + 1
    listed = scene.top[b'Definitions']
    total = 0
    for n in listed.inside:
        if n.name == b'ObjectType':
            kind = n.values()[0]
            if kind in counts and kind in (b'Model', b'NodeAttribute', b'Deformer'):
                swap(n, b'Count', record(b'Count', [counts[kind]]))
            total += n.one(b'Count').values()[0]
    swap(listed, b'Count', record(b'Count', [total]))


def patched(person, design, level):
    """The bytes of one detail level with its cloth joints."""
    path = fbx.STAGE / level / f'{person.stem}.fbx'
    head, nodes, foot = load(path)
    if dump(head, nodes, foot) != path.read_bytes():
        raise ValueError(f'{path.name} does not come out as it went in')
    scene = Scene(nodes)
    if lost := set(design['known']) ^ set(scene.joint):
        raise ValueError(f'{path.name} has other joints: {sorted(lost)}')
    joints, names = add_joints(scene, design), [*design['known'], *design['names']]
    changes = spread(person, design, level, path)
    for mesh in [k for k, (kind, _, sub) in scene.kind.items() if (kind, sub) == (b'Geometry', b'Mesh')]:
        part = scene.kind[mesh][1].removeprefix(f'{person.stem}_').split('.')[0]
        if part not in changes:
            continue
        which, ids, w = changes[part]
        if isinstance(which, dict):
            v = np.round(scene.by[mesh].one(b'Vertices').values()[0].reshape(-1, 3) * (1., -1., 1.), 4)
            row = np.array([which.get(place, -1) for place in map(tuple, v)])
            which = np.flatnonzero(row >= 0)
            pattern = dense(ids[row[which]], w[row[which]], len(names))
            ids, w = divided(weights_of(scene, mesh, len(v), design['known'])[which], pattern, design['above'])
        reweight(scene, mesh, which, ids, w, names, joints)
    recount(scene)
    return dump(head, nodes, foot)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stamp(i, stem):
    """What a patched file was made of."""
    sources = [fbx.STAGE / level / f'{stem}.fbx' for level in fbx.LEVELS]
    return dict(recipe=RECIPE, design=digest(design_file(i)), sources=[digest(p) for p in sources])


def is_current(i, stem):
    note, files = OUT / f'{stem}.json', [OUT / level / f'{stem}.fbx' for level in fbx.LEVELS]
    if not note.is_file() or not all(f.is_file() for f in files):
        return False
    old = json.loads(note.read_text(encoding='utf8'))
    return old['made'] == stamp(i, stem) and old['files'] == [digest(f) for f in files]


def current(i, stem):
    """The folder of the patched files, or an error if they were made from another design."""
    if stem not in CHECKED:
        if not is_current(i, stem):
            raise SystemExit(f'{stem} is not patched with its present design. Run cloth_rig.py --ids {i}')
        CHECKED.add(stem)
    return OUT


def one(i):
    person = people.Person(i, cloth=False)
    note, want = OUT / f'{person.stem}.json', stamp(i, person.stem)
    files = [OUT / level / f'{person.stem}.fbx' for level in fbx.LEVELS]
    if is_current(i, person.stem):
        return f'{i:02d} {person.key}: unchanged'
    design, told = read_design(i, person), []
    for level, path in zip(fbx.LEVELS, files):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(patched(person, design, level))
        told.append(f'{path.stat().st_size / 2 ** 20:.1f} MiB')
    note.write_text(json.dumps(dict(made=want, files=[digest(f) for f in files], joints=design['names'], parents=design['parents'],
                                    atCm=(design['at'] * (100., -100., 100.)).round(5).tolist()), indent=1), encoding='utf8')
    return f'{i:02d} {person.key}: {len(design["names"])} cloth joints, {sum(len(w[0]) for w in design["weights"].values())} points, {", ".join(told)}'


def designed():
    return [i for i in range(1, 25) if design_file(i).is_file()]


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--ids', type=int, nargs='+')
    args = parser.parse_args(arguments)
    with ProcessPoolExecutor(4) as pool:
        for text in pool.map(one, args.ids or designed()):
            print(text, flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
