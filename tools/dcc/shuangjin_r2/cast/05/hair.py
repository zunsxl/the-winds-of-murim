"""The tea factor's right earlobe goes back to where it was before the clay side lock was taken off.

hair.py (settle) lets every point of the skin follow the nearest triangle of the sculpted hair that shrinks, and looks only among the
triangles that touch such hair. The clay lock passes less than 2.5 mm in front of this lobe. So some points of the lobe found a triangle
of the lock and went up to 14 mm along with it: a pale cone with a dark V beside it. Here the same rule is asked again with
the whole surface of the head, and a point follows the lock only where the lock is really the nearest. Nothing else moves.
"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import core
import hair

LOBE, REACH = (-.0856, -.0319, 1.4437), .020     # the end of the shrunk lock in the bind pose, and how far round it (metres)


def apply(ctx):
    mesh, here, skin = ctx.body.data, core.vertices(ctx.body), ctx.notes['face'].skin
    mine = np.flatnonzero(np.linalg.norm(here - LOBE, axis=1) < REACH)
    # Closing the lock renumbered the points, so each one is found again by its place on the map.
    edge, uv = np.empty(len(mesh.loops), 'i'), np.empty(2 * len(mesh.loops), 'f')
    mesh.loops.foreach_get('vertex_index', edge)
    mesh.uv_layers.active.data.foreach_get('uv', uv)
    slot, start = np.empty(len(mesh.polygons), 'i'), np.empty(len(mesh.polygons), 'i')
    mesh.polygons.foreach_get('material_index', slot)
    mesh.polygons.foreach_get('loop_total', start)
    chart = np.column_stack((uv.reshape(-1, 2), 9. * np.repeat(slot, start)))
    first = {int(v): k for k, v in reversed(list(enumerate(edge)))}
    before = np.column_stack((np.asarray(skin.uv).reshape(-1, 2), 9. * np.repeat(np.asarray(skin.mat), 3)))
    places = KDTree(len(before))
    for k, co in enumerate(before):
        places.insert(co, k)
    places.balance()
    hits = [places.find(chart[first[int(j)]])[1:] for j in mine]
    corner, gap = (np.array(q) for q in zip(*hits))
    mine, was = mine[gap < 1e-6], np.asarray(skin.tri).ravel()[corner[gap < 1e-6]]
    v, tri = np.asarray(skin.v, 'd'), np.asarray(skin.tri)
    facing = np.zeros_like(v)
    for k in range(3):
        np.add.at(facing, tri[:, k], np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]))
    data = hair.solved(ctx.p.i)
    old, new = data['old'] * .001 + data['nose'], data['new'] * .001 + data['nose']
    near = data['tri'][(np.linalg.norm(old[data['tri']] - LOBE, axis=2) < 4. * REACH).any(1)]
    tree, move = BVHTree.FromPolygons(old.tolist(), near.tolist()), np.zeros_like(here)
    for j, i in zip(mine, was):
        found = [(far + (0. if normal.dot(Vector(facing[i])) > 0. else .0015), k, point)
                 for point, normal, k, far in tree.find_nearest_range(Vector(v[i]), .0025)]
        if found:
            _, k, point = min(found, key=lambda q: q[0])
            move[j] = v[i] + hair.share(old[near[k]], np.array(point)) @ (new - old)[near[k]] - here[j]
    far = 1000. * np.linalg.norm(move, axis=1)
    move[far < .05] = 0.
    for block in mesh.shape_keys.key_blocks if mesh.shape_keys else ():
        co = np.empty(3 * len(here), 'f')
        block.data.foreach_get('co', co)
        block.data.foreach_set('co', (co.reshape(-1, 3) + move).astype('f').ravel())
    mesh.vertices.foreach_set('co', (here + move).astype('f').ravel())
    mesh.update()
    print(f'EAR 05: {len(mine)} points of the right ear asked again, {(far >= .05).sum()} went back, by at most {far.max():.1f} mm', flush=True)
    if not 5 <= (far >= .05).sum() <= 60:
        raise ValueError('05: the right earlobe is not as it was when this was written. Look at it again')
