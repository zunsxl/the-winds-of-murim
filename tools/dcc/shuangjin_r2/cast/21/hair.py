"""21: the old clay under the braid gets slimmer than the hair on it, and the locks round its foot get a root on the skin that is left.

The sculpted braid was up to 18 mm wider than the plait of cards. The costume stage cuts that clay where it meets the new jacket, and
it stood beside the plait as flat black shreds with a jagged edge. It moves in under the cards here, before the clothes go on. The upper
braid stays as it is.

The costume stage also takes away clay under the foot of the braid, and roots there stood 1 to 5 mm off the skin. They go onto skin that
stays, .7 mm deep, inside the standard's 1 mm.

A card is told by the place of its root and its number of rows, not by its own number. No other card changes. The mesh
and the groom file both change, because the detail levels and check.py read that file again. A new solve writes a file without the mark
'fitted', and the next build moves these rows again.
"""
import os
import subprocess
from zlib import crc32

import numpy as np

# Root as the solver gives it, number of rows, and what each row moves by, counted from the root. Three numbers move the whole row, a group
# of threes its points one by one. In mm, X to the left, Y back, Z up, places from the tip of the nose.
MOVES = (
    ((-85.03, 86.65, -119.29), 5, {0: (-2.9, 2.3, -1.6)}),
    ((-94.54, 137.14, -91.27), 9, {0: (-0.3, 0.2, -0.1), 1: (-0.8, 0.4, -0.3)}),
    ((-95.37, 134.04, -93.91), 8, {0: (1.9, -0.7, 0.2)}),
    ((-95.63, 141.75, -96.53), 9, {0: (2.6, -1.6, -0.8)}),
    ((-96.7, 141.41, -98.18), 8, {0: (2.8, -2.2, -0.4)}),
    ((-95.44, 125.69, -98.71), 5, {0: (-0.5, -0.4, 0.3)}),
    ((-84.95, 85.52, -120.88), 7, {0: (-3.3, 2.7, -1.9)}),
    ((-85.63, 86.74, -119.21), 8, {0: (-2.2, 3.8, -0.7)}),
    ((-83.49, 84.78, -121.75), 7, {0: (-3.4, 2, -5.7)}),
    ((-85.65, 86.25, -119.52), 7, {0: (-4.4, 3.5, -2.5)}),
    ((-87.2, 87.36, -119.06), 7, {0: (-2.2, 3.8, -0.7)}),
    ((-87.99, 88.51, -118.14), 8, {1: (0.1, 0.2, -1.4), 2: (0.3, 0.5, -2.1), 3: (0.8, 1, -2.2), 4: (1.2, 1.5, -1.7), 5: (1.1, 1.7, -0.7), 6: (0.5, 1.3, -0.1), 7: (0, -0.2, 0.1)}),
    ((-89.91, 90.97, -118.04), 9, {0: (-0.9, 1.6, -0.6)}),
    ((-88.02, 87.73, -118.06), 8, {0: (-1.9, 3.4, -0.6)}),
    ((-96.24, 92.93, -120.75), 9, {7: ((-1.3, 1.6, 4.7), (-1, 2.2, 4.8)), 8: ((-4, 4.2, 8.5), (-2.6, 6, 8.7))}),
    ((-102.57, 59.87, -151.99), 7, {0: (-0.4, 0.2, -0.1)}),
    ((-104.11, 59.35, -153.62), 7, {0: (1.9, -0.5, 0.4)}),
    ((-107.04, 60.67, -155.36), 6, {0: (4, -1.4, 0.9)}),
    ((-108.4, 59.8, -157.94), 5, {0: (5.2, -1.3, 1.3)}),
    ((-106.49, 60.59, -154.82), 6, {0: (4.2, -1.1, 1)}),
    ((-107.53, 60.54, -156.14), 5, {0: (5.6, -1.4, 1.3)}),
    ((-108.54, 59.69, -159.7), 5, {0: (6.8, -2.5, 3.2)}),
    ((-67.06, 172.34, -69.36), 10, {0: (-0.5, 0.6, 0)}),
    ((-62.81, 170.51, -69.68), 11, {0: (0.1, 0.5, -0.6)}),
    ((-93.72, 79.88, -130.75), 8, {0: (0.3, -0.2, 0), 1: (-0, 0.2, -0.2)}),
    ((-96.92, 81.84, -130.08), 8, {0: (-0.2, -0.2, 0.2), 1: (0.1, 0.2, -0.3)}),
    ((-97.63, 82.29, -130.27), 9, {0: (-0.6, -0.4, 0.5)}),
    ((-100.7, 81.89, -132.74), 8, {0: (-0.5, -0.4, 0.6)}),
    ((-105.42, 83.53, -134.76), 8, {0: (3.5, 0.1, 0.1)}),
    ((-106.04, 83.15, -135.38), 8, {0: (3.1, 0.4, -0.2)}),
    ((-106.96, 81.22, -138.55), 6, {0: (4.2, 0.4, -0.2)}),
    ((-106.29, 82.68, -135.96), 7, {0: (4.2, 0, 0.2)}),
    ((-106.49, 81.36, -137.51), 6, {0: (4.3, 0.3, -0.1)}),
    ((-106.95, 79.85, -140.37), 6, {0: (5.6, 1.2, 0.7)}),
    ((-87.03, 102.16, -109.93), 8, {5: (1, -0, -0.7), 6: (2.7, -0, -1.9), 7: (4.9, -0, -3.5)}),
    ((-88.95, 101.64, -108.86), 8, {5: (1.1, -0, -0.8), 6: (3.1, -0, -2.2), 7: (5.6, -0.1, -4)}),
    ((-89.61, 102.92, -108.87), 8, {5: (1.5, -0, -1), 6: (4, -0, -2.9), 7: (7.4, -0.1, -5.3)}),
    ((-91.62, 105.93, -108.81), 10, {7: (1.8, -0, -1.3), 8: (5, -0, -3.6), 9: (9.1, -0.1, -6.5)}),
    ((-96.36, 109.38, -111.92), 9, {6: (-0.4, -0.2, -0.2), 7: (-1, -0.6, -0.6), 8: (-1.8, -1.1, -1.1)}),
    ((-100.38, 110.2, -115.39), 9, {0: (2.6, -0.6, 0.2)}),
    ((-100.94, 110.13, -117.14), 8, {0: (2.4, -0.6, 0.2)}),
    ((-101.51, 105.84, -122.14), 7, {0: (3.1, -1, 0.2)}),
    ((-99.97, 110.42, -114.65), 8, {0: (2, -0.5, 0.2)}),
    ((-100.81, 108.48, -119.01), 8, {0: (3.4, -0.6, 0.6)}),
    ((-101.68, 105.54, -122.09), 7, {0: (3.8, -0.8, 0.1)}),
    ((-88.58, 62.59, -143.31), 6, {0: (0.8, 0.4, -0.4)}),
    ((-90.95, 63.4, -141.6), 7, {0: (-1.9, 0.6, -3.7)}),
    ((-87.89, 61.13, -145.48), 6, {0: (0.6, 1.5, 0.1)}),
    ((-90.37, 62.79, -142.25), 7, {0: (-4, 1.3, -3.4)}),
    ((-91.62, 63.87, -141.23), 7, {0: (-2.1, 4.5, 0.3)}),
    ((-91.83, 63.22, -141.99), 7, {0: (-2, 0.7, -3.8)}),
    ((-94.09, 65.86, -141.22), 7, {0: (1.2, 1.3, 1)}),
    ((-92.06, 63.08, -141.2), 7, {0: (-2.2, 0.7, -4.1)}),
    ((-94.66, 66.62, -140.84), 7, {0: (0.1, 0.2, 0.1)}),
    ((-96.96, 47.44, -175.59), 10, {9: ((-2.5, -1, 1.2), (-2.4, -1.1, 1.4))}),
    ((-96.98, 46.9, -176.1), 11, {10: ((-2.8, -0.3, 0.5), (-1.9, -0.7, 1.9))}),
    ((-96.75, 46.11, -176.38), 10, {9: ((-2.8, -0.3, 0.9), (-2.5, -0.6, 1.4))}),
    ((-96.25, 45, -177.19), 10, {0: (0.7, -0.8, 1.6), 9: ((-5.6, -1.5, 2.4), (-5.5, -1.5, 2.8))}),
    ((-96.55, 44.73, -178.2), 10, {0: (-2, 0.3, -0.6)}),
    ((-95.97, 42.81, -178.91), 10, {0: (-0.6, -1.7, -0)}),
    ((-95.9, 42.6, -179.22), 10, {0: (-0.7, -1.4, -0)}),
)
# Inner locks that would span a gap to the skin now. They lie hidden under the others and are left out.
GONE = (
    (-101.13, 110.37, -115.59),
    (-92.8, 108.73, -108.19),
    (-95.1, 67.29, -140.77),
    (-96.99, 68.71, -140.01),
    (-96.9, 46.33, -176.62),
)
NEAR = .05
MARK = crc32(repr((MOVES, GONE)).encode())

CARD = ('size', 'dye', 'root', 'layer', 'rank', 'tag')      # one row per card
POINT = ('p', 'n', 'uv')                                    # one row per point


def away(data, places):
    """Cards that root at one of these places."""
    if not len(places):
        return np.zeros(len(data['root']), bool)
    return np.linalg.norm(data['root'][:, None]-np.array(places), axis=2).min(1) < NEAR


def fitted(data):
    """The groom with these rows moved, or None when that is done."""
    if 'fitted' in data:
        if int(data['fitted']) != MARK:
            raise ValueError('21: the groom file holds other moves than this table. Delete hair/groom/21.npz, the hair stage solves it again')
        return None
    size = data['size']
    start = np.r_[0, np.cumsum(size.prod(1))]
    data = {**data, 'p': data['p'].copy(), 'n': data['n'].copy(), 'fitted': np.array(MARK)}
    for place, count, rows in MOVES:
        found = np.flatnonzero((np.linalg.norm(data['root']-np.array(place), axis=1) < NEAR) & (size[:, 0] == count))
        if len(found) != 1:
            raise ValueError(f'21: {len(found)} cards of {count} rows root at {place}, not one. The solve is another one, measure the moves again')
        k = found[0]
        p, n = (data[key][start[k]:start[k+1]].reshape(*size[k], 3) for key in ('p', 'n'))     # views into data
        if rows.get('turn'):
            p[0], n[0] = p[0, ::-1].copy(), n[1]
        for row, move in rows.items():
            if row != 'turn':
                p[row] += np.array(move, p.dtype)
    gone = away(data, GONE)
    if gone.sum() != len(GONE):
        raise ValueError(f'21: {gone.sum()} cards root at the places in GONE, not {len(GONE)}. The solve is another one, measure again')
    points = np.repeat(~gone, size.prod(1))
    return {k: v[~gone] if k in CARD else v[points] if k in POINT else v for k, v in data.items()}


def slimmer(v, cards, top=-45., full=-70., end=-182., inside=3.2, soft=3.):
    """How far each point of the clay (mm from the nose) moves so that it lies inside the hair that covers it."""
    turn = lambda q: np.arctan2(q[:, 1], q[:, 0])
    cards = cards[cards[:, 2] < top+15.]
    z = np.arange(cards[:, 2].min(), top+16., 5.)
    middle = np.stack([np.stack([.5*(np.percentile(c, 5)+np.percentile(c, 95)) for c in cards[np.abs(cards[:, 2]-h) < 8.][:, :2].T]) for h in z])
    axis = lambda p: np.stack([np.interp(p[:, 2], z, middle[:, k]) for k in (0, 1)], 1)
    c = cards[:, :2]-axis(cards)
    reach, way = np.linalg.norm(c, axis=1), turn(c)
    shift = np.zeros_like(v)
    for k in np.flatnonzero(v[:, 2] < top):
        q = v[k:k+1, :2]-axis(v[k:k+1])
        r = float(np.linalg.norm(q))
        near = (np.abs(cards[:, 2]-v[k, 2]) < 6.) & (np.abs((way-turn(q)+np.pi) % (2.*np.pi)-np.pi) < .4)
        most = np.percentile(reach[near], 65) if near.sum() > 5 else 4.
        aim = max(most-inside, 2.5)
        if r > aim:
            shift[k, :2] = q[0]*(aim/r-1.)*min(np.clip((top-v[k, 2])/(top-full), 0., 1.), np.clip((v[k, 2]-end)/12., 0., 1.))
    # Neighbours move together, or the faces between them would fold. What lay inside stays.
    out = shift.copy()
    for k in np.flatnonzero((shift != 0.).any(1)):
        w = np.exp(-((v-v[k])**2).sum(1)/(2.*soft**2))
        out[k] = w @ shift/w.sum()
    return out


def unfold(mesh, here, mine, shift, rounds=400):
    """Where slimming turned a face over or crushed it, its corners move together. Points beside the clay stay."""
    mesh.calc_loop_triangles()
    tri = np.empty(3*len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('vertices', tri)
    tri, own = tri.reshape(-1, 3), np.zeros(len(here), bool)
    own[mine] = True
    tri, full = tri[own[tri].any(1)], np.zeros_like(here)
    full[mine] = shift
    side = lambda v: np.cross(v[tri[:, 1]]-v[tri[:, 0]], v[tri[:, 2]]-v[tri[:, 0]])
    was = side(here)
    size = np.linalg.norm(was, axis=1)
    for _ in range(rounds):
        now = side(here+full)
        left = np.linalg.norm(now, axis=1)
        bad = ((was*now).sum(1) < .15*size*left) | ((left < size/12.) & (size > .02))
        if not bad.any():
            break
        total, count = np.zeros_like(full), np.zeros(len(full))
        np.add.at(total, tri[bad].ravel(), np.repeat(full[tri[bad]].mean(1), 3, 0))
        np.add.at(count, tri[bad].ravel(), 1.)
        k = count > 0
        full[k] = .4*full[k]+.6*total[k]/count[k][:, None]
        full[~own] = 0.
    return full[mine]

def hold(ctx, mine, here, top=-158., full=-176.):
    """Hang the clay of the loose end on neck and spine by height, as hair.py hangs the plait. Half on the collarbone it left the hair when the arm rose."""
    import hair
    bones = [b for b in hair.CHAIN if b in ctx.arm.data.bones]
    joint = np.array([ctx.arm.matrix_world @ ctx.arm.data.bones[b].head_local for b in bones])[:, 2]
    high = np.array([(ctx.body.matrix_world @ ctx.body.data.vertices[k].co).z for k in mine])
    place = np.interp(-high, -joint, np.arange(len(bones)))
    ladder = np.maximum(1.-np.abs(place[:, None]-np.arange(len(bones))), 0.)
    groups = ctx.body.vertex_groups
    for k, steps, share in zip(mine.tolist(), ladder, np.clip((top-here[mine, 2])/(top-full), 0., 1.)):
        if share <= 0.:
            continue
        weight = {groups[g.group].name: g.weight*(1.-share) for g in ctx.body.data.vertices[k].groups}
        for bone, w in zip(bones, steps):
            weight[bone] = weight.get(bone, 0.)+w*share
        most = sorted(((w, b) for b, w in weight.items() if w > .004), reverse=True)[:4]
        for g in [g.group for g in ctx.body.data.vertices[k].groups]:
            groups[g].remove([k])
        for w, bone in most:
            (groups.get(bone) or groups.new(name=bone)).add([k], w/sum(q for q, _ in most), 'REPLACE')


def slim(ctx, data):
    """Move the clay of the braid in under its cards, in every face shape. data is the untouched solve, so the clay does not depend on MOVES or GONE."""
    from mathutils import Vector
    from mathutils.kdtree import KDTree
    import core
    names = data['names'].tolist()
    clay = data['new'][np.isin(data['region'], [names.index(n)+1 for n in ('plait', 'tail')])].astype('d')
    tree = KDTree(len(clay))
    for k, q in enumerate(clay):
        tree.insert(Vector(q), k)
    tree.balance()
    size = data['size']
    use = np.isin(data['tag'], (0, 1, 3)) & (data['layer'] < 2)
    p = data['p'][np.repeat(use, size.prod(1))].astype('d')
    p = p[(p[:, 2] < 20.) & (p[:, 0] < -25.)]
    p = p[[tree.find(Vector(q))[2] < 30. for q in p]]
    here = (core.vertices(ctx.body)-data['nose'])*1000.
    mine = np.flatnonzero((here[:, 2] < -45.) & (here[:, 0] < -25.))
    mine = mine[[tree.find(Vector(here[k]))[2] < .3 for k in mine]]
    shift = np.zeros_like(here)
    mesh = ctx.body.data
    shift[mine] = unfold(mesh, here, mine, slimmer(here[mine], p))*.001
    if mesh.shape_keys:
        for block in mesh.shape_keys.key_blocks:
            co = np.empty(3*len(block.data), 'f')
            block.data.foreach_get('co', co)
            block.data.foreach_set('co', (co.reshape(-1, 3)+shift).astype('f').ravel())
    mesh.vertices.foreach_set('co', (core.vertices(ctx.body)+shift).astype('f').ravel())
    mesh.update()
    hold(ctx, mine, here)
    far = np.linalg.norm(shift, axis=1)*1000.
    print(f'HAIR 21 clay under the braid slimmer: {int((far > .1).sum())} of {len(mine)} points, {far.max():.1f} mm at most', flush=True)


def file(path):
    """Move the rows in the groom file. The new groom, or None when they were moved before."""
    with np.load(path) as f:
        data = fitted({k: f[k] for k in f.files})
    if data is None:
        return None
    part = path.with_name(f'{path.stem}.{os.getpid()}.part.npz')
    np.savez_compressed(part, **data)
    part.replace(path)      # Another build may be reading the old file.
    return data


def apply(ctx):
    import core
    import hair
    path = hair.GROOM / f'{ctx.p.i:02d}.npz'
    with np.load(path) as f:
        fresh = 'fitted' not in f.files
    if not fresh:
        # The clay is measured on the untouched solve, so every build gives the same.
        subprocess.run([str(hair.PYTHON), '-B', str(core.HERE / 'hair_groom.py'), '--ids', str(ctx.p.i)], check=True)
    with np.load(path) as f:
        slim(ctx, {k: f[k] for k in f.files})
    file(path)
    print(f'HAIR 21 fitted to the dressed body, {len(MOVES)} cards, {len(GONE)} left out', flush=True)
    # The hair at the forehead comes out from under the kerchief. This lays the hair again too.
    core.hook(7, 'hair').under_cloth(ctx)
