"""Hair comes out from under the scarf and not from its top. 02, 17, 20, 21 and 23 load this step from here.

The scarf is part of the body's skin. Locks that grow at its edge had their cut roots on it and stood there like the teeth of a saw. Each
side of such a card now begins INSIDE millimetres behind the edge, DEEP under the cloth, and comes out where the cloth ends. Its further
way, its number of rows and its place in the atlas stay. A groom that was changed carries the mark 'under_cloth', a new solve has none.

The work needs SciPy, so Blender starts Python for it, as hair.py does for the solve:
    python -B hair.py NN [groom.npz]
"""
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve()
INSIDE, DEEP, OUT = 4., .7, 3.      # mm
CARD, POINT = ('size', 'dye', 'root', 'layer', 'rank', 'tag'), ('p', 'n', 'uv')     # rows per card, rows per point
PARTING = 95.      # locks that start above this run along the edge first and touch the cloth again further on: they keep the short window
REACH = 9.                          # a card counts when its root is this close to the edge of the cloth


def crossing(line, on, s, window=24.):
    """Where a line leaves the cloth for good, within its first millimetres (window, of which 8 lie before the root). None when it never lies on cloth or never leaves it."""
    first = s < s[0]+window
    hit = np.flatnonzero(on & first)
    if not len(hit) or hit[-1]+1 >= first.sum():
        return None
    return s[hit[-1]+1]


def card(p, n, uv, surface, cloth, free=5., window=24.):
    """New rows for one card, or None when it does not come from the cloth. free: how far one side may start before the other."""
    rows, rails = p.shape[:2]
    if rows < 5:
        return None
    ways = []
    for k in range(rails):
        q = p[:, k]
        back = q[0]-q[1]
        back /= max(np.linalg.norm(back), 1e-6)
        q = np.concatenate([[q[0]+8.*back], q])
        s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]-8.
        fine = np.arange(s[0], s[-1], .5)
        line = np.stack([np.interp(fine, s, q[:, j]) for j in range(3)], 1)
        ways.append((s, q, crossing(line, cloth(line), fine, window)))
    found = [w[2] for w in ways if w[2] is not None]
    if not found or max(found)+OUT > .6*min(w[0][-1] for w in ways):
        return None
    new, normal, map_ = p.copy(), n.copy(), uv.copy()
    for k, (s, q, at) in enumerate(ways):
        at = np.mean(found) if at is None else np.clip(at, np.mean(found)-free, np.mean(found)+free)
        where = np.r_[at-INSIDE, at+.4, np.linspace(at+OUT, s[-1], rows-2)]
        old = s[1:]
        new[:, k] = np.stack([np.interp(where, s, q[:, j]) for j in range(3)], 1)
        if where[0] < s[0]:
            new[0, k] = q[0]+(q[0]-q[1])/8.*(s[0]-where[0])
        normal[:, k] = np.stack([np.interp(where, old, n[:, k, j]) for j in range(3)], 1)
        map_[:, k, 1] = np.interp(where, old, uv[:, k, 1])
    map_[..., 1] = map_[..., 1].mean(1, keepdims=True)      # a row lies on one line of the map
    # Two rows on one line of the map would be triangles without area.
    turn = np.sign(uv[-1, 0, 1]-uv[0, 0, 1])
    for r in range(1, rows):
        if turn*(map_[r, 0, 1]-map_[r-1, 0, 1]) < .004:
            map_[r, :, 1] = map_[r-1, :, 1]+turn*.004
    first, last, end = map_[0, 0, 1], map_[-1, 0, 1], uv[-1, 0, 1]
    if turn*(last-end) > 0.:
        map_[..., 1] = first+(map_[..., 1]-first)*(end-first)/(last-first)
    return new, normal/np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-9), map_


def sink(p, surface, exact, corner):
    """The first row lies DEEP under the cloth, the second just under its edge, the third above the hair."""
    part = corner[(np.abs(corner.mean(1)*1000.-p[0].mean(0)) < 40.).all(1)]
    for row, deep in ((0, DEEP), (1, .2)):
        for _ in range(4):
            p[row] -= surface.read(p[row])['n']*np.clip(exact(p[row]*.001, part)+deep, -6., 12.)[:, None]
    there = surface.read(p[2])
    p[2] += there['n']*np.maximum(.5-((p[2]-there['foot'])*there['n']).sum(1), 0.)[:, None]


def folded(p, n):
    """Whether a half of any square faces against its normals, or two rows cross."""
    a, b, c, d = p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]
    na, nb, nc, nd = n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]
    up = np.sign((np.cross(b-a, c-a)*(na+nb+nc+nd)).sum(2))
    halves = ((a, b, c, na+nb+nc), (a, c, d, na+nc+nd), (a, b, d, na+nb+nd), (b, c, d, nb+nc+nd))
    way = np.diff(p.mean(1), axis=0)
    way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    return min(((np.cross(q-o, r-o)*m).sum(2)*up).min() for o, q, r, m in halves) <= 0. or (way[1:]*way[:-1]).sum(1).min() < -.2


def change(number, path, whole=False):
    """whole: take every lock at the scarf, however long it lies there, along an evened line. Locks that never leave the cloth go."""
    sys.path.insert(0, str(HERE.parents[2]))
    import core
    import hair_chart
    import hair_groom
    import hair_maps
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    with np.load(path) as f:
        data = {k: f[k] for k in f.files}
    if 'under_cloth' in data:
        return
    body = hair_groom.Body(number)
    v, hair = data['new'].astype('d'), data['region'] > 0
    skin = hair_maps._vertex(body, hair_chart.textures(core.person(number), 'MSK', True))[:, 0] > 90.
    cloth = ~skin & ~hair & (v[:, 2] > -60.)
    if whole:
        # Brows, eyes and lips are no skin in the map either. Only the large piece on top of the head is the scarf.
        ids = np.flatnonzero(cloth)
        _, piece = connected_components(body.graph[ids][:, ids], directed=False)
        cloth = np.zeros(len(v), bool)
        cloth[ids[piece == np.bincount(piece).argmax()]] = True
    rim = cloth & (body.graph @ hair.astype('d') > 0)
    tree = cKDTree(v[rim])
    near = body.tri[v[body.tri][:, :, 2].min(1) > -80.]
    field = cloth.astype('d')
    if whole:
        for _ in range(14):
            field = np.where(cloth | hair, .5*field+.5*(body.mean @ field), field)
        field = np.where(v[:, 2] > PARTING-13., cloth, field)      # beside the parting an evened line bares the skin
    surface = hair_groom.Surface(v, near, .9, n=body.normals(v), c=field)
    exact, corner = core.first_pass('hair_check').proximity, v[near]*.001
    # Where the settings draw the edge of the hair from above ('also'), the locks keep to that line. The mesh is too coarse for a clean one.
    drawn = [o for m in core.settings(number, 'hair').get('masses', []) for o in m.get('also', ()) if o.get('side') == 'top']

    def covered(line):
        on = surface.read(line)['c'] > .5
        for o in drawn:
            high = (line[:, 2] > o['depth'][0]-15.) & (line[:, 2] < o['depth'][1]+15.)
            on = np.where(high, ~hair_groom.inside(line[:, :2], o['poly']), on)
        return on

    size = data['size']
    start = np.r_[0, np.cumsum(size.prod(1))]
    moved, gone = 0, np.zeros(len(size), bool)
    for k in np.flatnonzero(data['layer'] < 3):
        cut = np.s_[start[k]:start[k+1]]
        shape = (*size[k], -1)
        p, n, uv = (data[key][cut].reshape(shape).astype('d') for key in ('p', 'n', 'uv'))
        if tree.query(p[0].mean(0))[0] > REACH:
            continue
        for free in (5., 1.5, 0.):
            found = card(p, n, uv, surface, covered, free, 56. if whole and p[0, :, 2].mean() < PARTING else 24.)
            if found is None:
                break
            sink(found[0], surface, exact, corner)
            if not folded(*found[:2]) or folded(p, n):
                break
        else:
            found = None        # it folds at any place, so it stays as it was
        if found is None:
            gone[k] = whole and covered(p.reshape(-1, 3)).mean() > .5
            continue
        p, n, uv = found
        for key, value in (('p', p), ('n', n), ('uv', uv)):
            data[key][cut] = value.reshape(-1, value.shape[-1])
        data['root'][k] = p[0].mean(0)
        moved += 1
    if gone.any():
        points = np.repeat(~gone, size.prod(1))
        data = {key: value[~gone] if key in CARD else value[points] if key in POINT else value for key, value in data.items()}
    data['under_cloth'] = np.array(moved)
    part = path.with_name(f'{path.stem}.{os.getpid()}.part.npz')
    np.savez_compressed(part, **data)
    part.replace(path)      # Another build may be reading the old file.
    print(f'HAIR {number:02d} {moved} locks come out from under the cloth, {int(gone.sum())} left out', flush=True)


def lay(ctx, data):
    """Lay the hair again from a changed list, on the same way as hair.apply."""
    import bpy
    import hair
    obj = ctx.object('Hair')
    old, new = obj.data, hair.mesh_of(ctx, data, 0, ctx.name('Hair')+'_new')
    obj.vertex_groups.clear()
    for group in new.vertex_groups:
        obj.vertex_groups.new(name=group.name)
    obj.data = new.data
    bpy.data.objects.remove(new, do_unlink=True)
    name = old.name
    bpy.data.meshes.remove(old)
    obj.data.name = name
    hair.follow(ctx, obj)


def under_cloth(ctx, *more):
    """Change the groom file when it is a fresh solve, and lay the hair from it."""
    import hair
    path = hair.GROOM / f'{ctx.p.i:02d}.npz'
    subprocess.run([str(hair.PYTHON), '-B', str(HERE), str(ctx.p.i), str(path), *more], check=True)
    with np.load(path) as f:
        data = {k: f[k] for k in f.files}
    lay(ctx, data)


def apply(ctx):
    under_cloth(ctx, 'whole')


if __name__ == '__main__':
    change(int(sys.argv[1]), Path(sys.argv[2]), 'whole' in sys.argv[3:])
