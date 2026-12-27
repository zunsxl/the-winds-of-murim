"""Name every piece of the first-pass Equipment mesh, then remove the modern ones.

The first pass joined its props into one mesh and dropped their names. Its
generators still run without Blender and the joined mesh keeps their vertex
order, so each island can be matched to the part that made it. The names stay
on the mesh as the integer point attribute `Piece` and the JSON list
`obj['pieces']`, for any stage that wants to move, recolour or remove a prop.

cast/<NN>/costume.json, all optional:
  "strip":  extra part names to remove, or "slot/name" for one hook only
  "keep":   names from MODERN that this person keeps, or small parts that stay although their carrier goes
"""
import json
import re

import numpy as np

import geometry
import hang

# Webbing, its slider and the blocks that held loads off the back.
MODERN = {
    'Shoulder webbing', 'Bound edge', 'Bent bronze keeper', 'Keeper bar', 'Tongue',
    'Folded saddle tie', 'Sash bearing', 'Bound seat',
}
SEAT = (('Folded saddle tie', 40), ('Folded saddle tie', 40), ('Sash bearing', 24),
        ('Bound seat', 10), ('Bound seat', 10))
SLIDER = (('Bent bronze keeper', 56), ('Keeper bar', 14), ('Tongue', 14))


def islands(count, faces):
    """Label connected vertices. Labels are ordered by their first vertex."""
    label = np.arange(count)
    a = np.concatenate([faces[:, k] for k in range(faces.shape[1])])
    b = np.concatenate([np.roll(faces, -1, axis=1)[:, k] for k in range(faces.shape[1])])
    while True:
        low = np.minimum(label[a], label[b])
        before = label.copy()
        np.minimum.at(label, a, low)
        np.minimum.at(label, b, low)
        label = label[label]
        if (label == before).all():
            return np.unique(label, return_inverse=True)[1]


def triangles(mesh):
    mesh.calc_loop_triangles()
    out = np.empty(3 * len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('vertices', out)
    return out.reshape(-1, 3)


def generated(i):
    """(slot, name, vertex count) of the trade props, in the order they were joined."""
    import civic
    import upland
    import waterfront
    model = geometry.Model()
    (waterfront if i <= 8 else civic if i <= 16 else upland).build(model, i)
    out = [(p.anchor, p.name, len(p.verts)) for p in model.parts]
    for slot in dict.fromkeys(p.anchor for p in model.parts):
        if slot != 'back':
            model.anchor(slot)
            out += [(slot, p.name, len(p.verts)) for p in
                    hang.thong(model, [q for q in model.parts if q.anchor == slot])]
    return out


def webbing(slot, take, sizes):
    """The seats of a load and the shoulder straps after it, for as long as the next islands have their sizes. take and sizes: see read()."""
    while sizes(5) == [n for _, n in SEAT]:
        for name, n in SEAT:
            take(slot, name, n)
    while len(sizes(3)) == 3 and sizes(1)[0] % 8 == 0 and sizes(3)[1:] == [sizes(1)[0] // 8 * 5] * 2:
        n = sizes(1)[0] // 8
        for name, size in (('Shoulder webbing', 8 * n), ('Bound edge', 5 * n), ('Bound edge', 5 * n)):
            take('harness', name, size)
        if sizes(3) == [n for _, n in SLIDER]:
            for name, size in SLIDER:
                take('harness', name, size)


def read(ctx):
    """Match the joined mesh to its parts. Returns [slot, name, first, last] rows."""
    mesh = ctx.gear.data
    count = len(mesh.vertices)
    label = islands(count, triangles(mesh))
    ends = np.r_[np.flatnonzero(np.diff(label)) + 1, count]
    if len(ends) != label.max() + 1:
        raise ValueError(f'Interleaved islands on {ctx.gear.name}')
    # Belt props first, then the loads, in the order gear.construct() visited them.
    known = generated(ctx.p.i)
    body = [r for r in known if r[1] not in ('Ring lashing', 'Slack thong')]
    ties = [r for r in known if r[1] in ('Ring lashing', 'Slack thong')]
    order = list(dict.fromkeys(r[0] for r in body))
    rows, at = [], 0

    def take(slot, name, size):
        nonlocal at
        if at + size not in ends and at + size != count:
            raise ValueError(f'{name} does not end on an island at {at} of {ctx.gear.name}')
        rows.append([slot, name, at, at + size])
        at += size

    def sizes(n):
        first = np.searchsorted(ends, at, 'right')
        return list(np.diff(np.r_[at, ends[first:first + n]]))

    for row in body:
        take(*row)
    for slot in order:
        for row in ties:
            if row[0] == slot:
                take(*row)
        if slot != 'back':
            continue
        webbing(slot, take, sizes)
    while at < count:
        slot = 'cape' if ctx.p.i == 2 and sizes(1)[0] == 28 else 'head'
        take(slot, 'Split reed' if slot == 'cape' else 'Hair ornament', sizes(1)[0])
    return rows


def label(ctx):
    """Store the names on the mesh. Safe to call twice."""
    mesh = ctx.gear.data
    if 'Piece' in mesh.attributes:
        return json.loads(ctx.gear['pieces'])
    rows = read(ctx)
    names = [f'{slot}/{name}' for slot, name, _, _ in rows]
    piece = np.zeros(len(mesh.vertices), 'i')
    for k, (_, _, a, b) in enumerate(rows):
        piece[a:b] = k
    mesh.attributes.new('Piece', 'INT', 'POINT').data.foreach_set('value', piece)
    ctx.gear['pieces'] = json.dumps(names)
    return names


def pick(ctx, wanted):
    """Vertex mask of the pieces called 'name', 'slot/name' or 'slot/*'."""
    names = label(ctx)
    hit = {k for k, full in enumerate(names) for w in wanted
           if w == full or w == full.split('/')[1] or (w.endswith('/*') and full.startswith(w[:-1]))}
    piece = np.empty(len(ctx.gear.data.vertices), 'i')
    ctx.gear.data.attributes['Piece'].data.foreach_get('value', piece)
    return np.isin(piece, list(hit))


def delete(obj, mask):
    """Remove the vertices in mask with every face that touches them."""
    import bmesh
    if not mask.any():
        return 0
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[k] for k in np.flatnonzero(mask)], context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return int(mask.sum())


def orphans(ctx, gone, small=.03, touch=.002):
    """Small parts whose carrier goes, such as the studs of a belt staple: their vertices as a mask, and how many parts.

    gone: the vertices that are about to be deleted. Parts that lie closer than `touch` hold each other. A small part stays
    if it is still held by a large one, directly or through others. A part that touched nothing that goes stays in any case.
    """
    from mathutils.bvhtree import BVHTree
    mesh = ctx.gear.data
    tri = triangles(mesh)
    v = np.empty(3 * len(mesh.vertices), 'f')
    mesh.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3).astype('d')
    own = islands(len(v), tri)
    count = own.max() + 1
    leaves = np.bincount(own, gone, count) > 0
    low, high = np.full((count, 3), 9.), np.full((count, 3), -9.)
    np.minimum.at(low, own, v)
    np.maximum.at(high, own, v)
    large = (high - low).max(axis=1) > small
    tree = BVHTree.FromPolygons(v.tolist(), tri.tolist(), all_triangles=True)
    holds = [set() for _ in range(count)]
    for k in np.flatnonzero(~large & ~leaves):
        for p in v[own == k].tolist():
            holds[k] |= {own[tri[f, 0]] for _, _, f, _ in tree.find_nearest_range(p, touch)}
        for j in holds[k] - {k}:
            holds[j].add(k)
    held = set(np.flatnonzero(large & ~leaves).tolist())
    grow = list(held)
    while grow:
        for j in holds[grow.pop()]:
            if not leaves[j] and j not in held:
                held.add(j)
                grow.append(j)
    lost = set()
    grow = np.flatnonzero(leaves).tolist()
    while grow:
        for j in holds[grow.pop()]:
            if not leaves[j] and j not in held and j not in lost:
                lost.add(j)
                grow.append(j)
    return np.isin(own, sorted(lost)), len(lost)


def apply(ctx):
    if ctx.gear is None:
        return
    rules = ctx.settings('costume')
    names = label(ctx)
    wanted = (MODERN - set(rules.get('keep', ()))) | set(rules.get('strip', ()))
    found = {n for n in wanted if any(re.fullmatch(re.escape(n).replace(r'/\*', '/.*'), f)
                                      or f.split('/')[1] == n for f in names)}
    missing = set(rules.get('strip', ())) - found
    if missing:
        raise ValueError(f'{ctx.p.i:02d} has no equipment called {sorted(missing)}')
    gone = 0
    if found:
        mask = pick(ctx, found)
        loose, count = orphans(ctx, mask)
        loose &= ~pick(ctx, rules.get('keep', ()))
        if loose.any():
            piece = np.empty(len(mask), 'i')
            ctx.gear.data.attributes['Piece'].data.foreach_get('value', piece)
            print(f'ORPHANS {ctx.p.i:02d} {count} small parts go with their carrier: '
                  f'{", ".join(sorted({names[k] for k in np.unique(piece[loose])}))}', flush=True)
        gone = delete(ctx.gear, mask | loose)
    ctx.notes['stripped'] = sorted(found)
    print(f'STRIP {ctx.p.i:02d} {gone} vertices: {", ".join(sorted(found)) or "nothing"}', flush=True)
