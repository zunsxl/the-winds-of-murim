"""Prove that Hua Yan's costume is the pinned one. Reads everything, changes nothing.

    python -B hero_lock.py                          texels, Python 3.12
    python -B slot.py blender hero_lock.py          mesh, weights, shapes, rig and materials

Costume is all sculpted gold and separate jewellery, everything below the collarbones that is
not loose hair, and above them the texels that hero_maps.py locked: straps, cords, chain,
coiffure and crown. That holds the bare skin below the collarbones as well. Its place, map and normals stay under this
strict test, but hero_ease.py may change its weights: lock_mesh.json lists each such point with its largest change, and
fails if one touches a costume face. lock_touching.json is the second test: every point on a costume face, or touching
one, has its pinned weights. Results go to Saved/ShuangjinR2/hero/lock_texels.json, lock_mesh.json and lock_touching.json.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import hero_core as hc

SAME = 1e-6                                 # weights that differ less are the same


def digest(data):
    return hashlib.sha256(data).hexdigest()


def finish(name, facts, faults, stop=True):
    facts['faults'] = faults
    (hc.HERE / f'{name}.json').write_text(json.dumps(facts, indent=1), encoding='utf-8')
    print(json.dumps({k: v for k, v in facts.items() if k != 'changed_skin_points'}, indent=1), flush=True)
    print(name, 'LOCKED' if not faults else 'BROKEN: ' + '; '.join(faults), flush=True)
    if faults and stop:
        raise SystemExit(1)


def texels():
    from PIL import Image
    from scipy.ndimage import binary_dilation
    import face_chart as fc
    d, faults, facts = hc.dump(), [], {}
    use = (d['body_slot'] == 0) & hc.locked(d) & (d['body_v'][d['body_tri']][..., 2].max(1) < hc.LOW)
    size = hc.SIZE
    below = np.zeros((size, size), bool)
    for _, r, c, _ in fc.raster(d['body_uv'][use].astype('d')*[size, -size] + [-.5, size - .5], size):
        below[r, c] = True
    below = binary_dilation(below, iterations=2)
    held = np.zeros(size*size, bool)
    held[np.load(hc.HERE / 'locked_texels.npz')['key']] = True
    held = held.reshape(size, size)
    # Two islands may touch in the gutter: a texel that skin above the chest owns is not costume.
    with np.load(hc.HERE / 'skin_texels.npz') as data:
        bare = np.zeros(size*size, bool)
        bare[data['key']] = True
    below &= ~bare.reshape(size, size)
    facts['costume texels below the collarbones'], facts['costume texels above'] = int(below.sum()), int(held.sum())
    for tag in hc.TAGS:
        name = f'T_HuaYan_Body_{tag}.png'
        a, b = (np.array(Image.open(folder / name)) for folder in (hc.PINNED_MAPS, hc.MAPS))
        if a.shape != b.shape:
            faults.append(f'{name} has another size or number of channels')
            continue
        moved = (a != b).any(-1)
        facts[name] = {'changed texels in all': int(moved.sum()), 'on costume below': int((moved & below).sum()),
                       'on costume above': int((moved & held).sum())}
        if (moved & (below | held)).any():
            faults.append(f'{name} changed on costume')
    others = sorted(p for p in hc.PINNED_MAPS.glob('*.png') if '_Body_' not in p.name)
    facts['maps in use straight from the pinned set'] = {p.name: digest(p.read_bytes()) for p in others}
    copies = [p.name for p in others if (hc.MAPS / p.name).exists()]
    if copies:
        faults.append(f'Working copies of locked maps: {copies}')
    finish('lock_texels', facts, faults)


def signature(mat):
    """Nodes, values and links of a material as plain text."""
    if not mat.use_nodes:
        return [mat.name, 'no nodes']
    out = []
    for n in sorted(mat.node_tree.nodes, key=lambda n: n.name):
        values = []
        for s in n.inputs:
            v = getattr(s, 'default_value', None)
            values.append((s.name, [round(float(x), 6) for x in v] if hasattr(v, '__len__') and not isinstance(v, str) else str(v)))
        image = getattr(n, 'image', None)
        out.append((n.name, n.bl_idname, values, image.name.split('.')[0] if image else ''))
    out += sorted((l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name) for l in mat.node_tree.links)
    return out


def image_bytes(image):
    import bpy
    return image.packed_file.data if image.packed_file else Path(bpy.path.abspath(image.filepath)).read_bytes()


def scene(path):
    """Materials and images of the body, and the rig."""
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    body = next(o for o in bpy.data.objects if o.name in ('BodyClean', hc.STEM + '_Body'))
    looks = {m.name: signature(m) for m in body.data.materials}
    images = {n.image.name.split('.')[0]: digest(image_bytes(n.image)) for m in body.data.materials
              for n in m.node_tree.nodes if getattr(n, 'image', None)}
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    rig = {b.name: np.vstack((np.array(b.matrix_local), np.array(arm.pose.bones[b.name].matrix))) for b in arm.data.bones}
    return body, looks, images, rig


def mesh():
    import bpy
    import hero_check
    d, faults, facts = hc.dump(), [], {}
    lock = hc.locked(d)
    _, looks, images, rig = scene(hc.SOURCE)
    body, looks2, images2, rig2 = scene(hc.HERE / 'stage' / '25.blend')
    m = body.data
    n = len(m.polygons)
    read = lambda items, field, size, kind='f': (lambda a: (items.foreach_get(field, a), a)[1])(np.empty(size, kind))
    v = read(m.vertices, 'co', 3*len(m.vertices)).reshape(-1, 3)
    tri = read(m.loops, 'vertex_index', 3*n, 'i').reshape(-1, 3)
    uv = read(m.uv_layers['UVMap'].uv, 'vector', 6*n).reshape(-1, 3, 2)
    normal = read(m.corner_normals, 'vector', 9*n).reshape(-1, 3, 3)
    slot = read(m.polygons, 'material_index', n, 'i')
    source = read(m.attributes['source_triangle'].data, 'value', n, 'i')
    use = np.flatnonzero(lock[source])
    # The two hair patches borrow the number of a hair triangle, so every other copy is a split.
    count = np.bincount(source[use], minlength=len(lock))
    facts['costume triangles'] = int(lock.sum())
    facts['missing'] = int((lock & (count == 0)).sum())
    whole = use[count[source[use]] == 1]
    split = use[count[source[use]] > 1]
    s = source[whole]
    p0 = d['body_v'][d['body_tri']]
    roll = np.stack([np.roll(np.arange(3), k) for k in range(3)])
    # The same corner may come first or not.
    gap = np.stack([abs(v[tri[whole]] - p0[s][:, r]).max((1, 2)) for r in roll])
    pick = roll[gap.argmin(0)]
    take = lambda a: np.take_along_axis(a[s], pick[..., None], 1)
    facts['whole triangles'] = len(whole)
    facts['largest move of a corner, m'] = float(gap.min(0).max())
    facts['largest move of a UV corner'] = float(abs(uv[whole] - take(d['body_uv'])).max())
    one = lambda a: a.astype('d')/np.linalg.norm(a.astype('d'), axis=-1, keepdims=True)
    turn = 2.*np.arcsin((np.linalg.norm(one(normal[whole]) - one(take(d['body_normal'])), axis=-1)*.5).clip(0., 1.))
    facts['largest turn of a normal, degrees'] = float(np.degrees(turn).max())
    facts['corners with a normal turned by more than 0.05 degrees'] = f'{int((np.degrees(turn) > .05).sum())} of {turn.size}'
    slots = np.array((0, 1, 2))[d['body_slot'][s]]
    facts['triangles with another material'] = int((slots != slot[whole]).sum())
    facts['triangles split in place'] = int(len(np.unique(source[split])))
    if len(split):
        a, b, c = p0[source[split]].astype('d').transpose(1, 0, 2)
        e, f, g = b - a, c - a, v[tri[split]].astype('d') - a[:, None]
        nn = np.cross(e, f)
        nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        facts['largest distance of a split corner from its plane, m'] = float(abs((g*nn[:, None]).sum(-1)).max())
    # Weights of the costume's vertices.
    names = [g.name for g in body.vertex_groups]
    w = np.zeros((len(v), len(names)), 'f')
    mine = np.unique(tri[whole])
    for k in mine.tolist():
        for g in m.vertices[k].groups:
            w[k, g.group] = g.weight
    old = d['body_w'][:, [list(d['body_names']).index(k) for k in names]]
    corner = np.take_along_axis(d['body_tri'][s], pick, 1)
    was = old[corner]
    change = np.zeros(len(v))
    np.maximum.at(change, tri[whole], abs(w[tri[whole]] - was/was.sum(-1, keepdims=True)).max(-1))
    # Bare skin may have eased weights, but no point of it that a costume face uses. Seams part points, so places count.
    _, first, place = np.unique(v, axis=0, return_index=True, return_inverse=True)
    place = place.ravel()
    skin, _ = hero_check.bare(body)
    cloth = np.zeros(len(first), bool)
    cloth[place[tri[~skin]]] = True
    most = np.zeros(len(first))
    np.maximum.at(most, place, change)
    moved = np.flatnonzero(most > SAME)
    faces = whole[(most[place[tri[whole]]] > SAME).any(1)]
    corner = v[tri[faces]].astype('d')
    facts['changed_skin_points'] = np.round(np.c_[v[first[moved]], most[moved]], 4).tolist()
    facts['changed points'], facts['area of the faces on them, m2'] = len(moved), round(float(np.linalg.norm(np.cross(
        corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0]), axis=1).sum()/2.), 4)
    facts['largest change of a skin weight'] = float(change.max())
    facts['touching_costume'] = int(cloth[moved].sum())
    covered = np.unique(place[mine])
    covered = covered[cloth[covered]]
    touching = {'rule': 'Every point that belongs to a costume face or touches one keeps its pinned weights',
                'points': len(covered), 'largest change of a weight': float(most[covered].max()), 'limit': SAME}
    # Face shapes.
    keys = m.shape_keys.key_blocks
    rest = read(keys[0].data, 'co', 3*len(v))
    # A vertex at the edge of the costume belongs to the skin beside it as well, so all of them count.
    hard = np.unique(tri[use[np.isin(hc.source_slots(d)[source[use]], (hc.GOLD, hc.JEWELRY))]])
    move = np.zeros(len(v))
    for block in keys[1:]:
        move = np.maximum(move, abs(read(block.data, 'co', 3*len(v)) - rest).reshape(-1, 3).max(1))
    facts['face shapes'] = len(keys) - 1
    facts['largest move of jewellery in any face shape, m'] = float(move[hard].max())
    facts['largest move of any costume vertex in a face shape, m'] = float(move[np.unique(tri[use])].max())
    # Materials, maps and rig.
    facts['materials the same'] = looks == {k: looks2.get(k) for k in looks}
    facts['maps'] = {k: 'same' if images2.get(k) == h else 'changed' for k, h in images.items()}
    facts['bones'] = len(rig)
    facts['largest change of a bone, m'] = float(max(abs(rig[k] - rig2[k]).max() for k in rig)) if set(rig) == set(rig2) else None
    for name, limit in (('missing', 0), ('largest move of a corner, m', 0.), ('largest move of a UV corner', 0.),
                        ('largest turn of a normal, degrees', .05), ('triangles with another material', 0),
                        ('touching_costume', 0), ('largest move of any costume vertex in a face shape, m', 0.),
                        ('triangles split in place', 0)):
        if facts.get(name, 0) > limit:
            faults.append(f'{name}: {facts[name]}')
    if not facts['materials the same'] or facts['largest change of a bone, m'] != 0.:
        faults.append('materials or rig')
    if any(v == 'changed' and '_Body_' not in k for k, v in facts['maps'].items()):
        faults.append('a locked map')
    wrong = touching['largest change of a weight'] > SAME or not len(covered)
    finish('lock_touching', touching, ['weights of the costume'] if wrong else [], stop=False)
    finish('lock_mesh', facts, faults + ['weights of the costume']*wrong)


if __name__ == '__main__':
    try:
        import bpy  # noqa: F401
    except ImportError:
        texels()
    else:
        mesh()
