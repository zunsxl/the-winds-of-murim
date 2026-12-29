"""Repair the florist's jaw under the former solid lock and finish her working dress."""

import numpy as np


def _patch(points, edges):
    """Harmonic coordinates of the folded skin in its fixed one-ring boundary."""
    # Bind space in mm. The pinched point straddles the face and body charts.
    near = np.linalg.norm(points - (62., -44., 1479.), axis=1) < 7.
    inside = np.flatnonzero(near)
    edges = edges[near[edges].any(axis=1)]
    rim = np.setdiff1d(edges, inside)
    if (len(inside), len(rim)) != (228, 21):
        raise ValueError('Expected the original packed R2 florist jaw and its unmodified rim')

    # Uniform edge weights let the crumpled triangles open up. Their lengths
    # and normals on the incoming mesh are unreliable.
    index = np.empty(len(points), dtype=int)
    index[inside] = np.arange(len(inside))
    index[rim] = len(inside) + np.arange(len(rim))
    i, j = index[edges].T
    adjacency = np.zeros((len(inside) + len(rim),) * 2)
    adjacency[i, j] = adjacency[j, i] = 1.
    rows = adjacency[:len(inside)]
    w = np.linalg.solve(np.diag(rows.sum(axis=1)) - rows[:, :len(inside)], rows[:, len(inside):])

    # Retain the cheek's fullness. Interpolate the residual from a rounded
    # surface, with a tighter curve across the jaw than along it.
    def curve(p):
        return .03 * (p[:, 1] + 44.)**2 + .02 * (p[:, 2] - 1479.)**2

    rest = w @ points[rim]
    rest[:, 0] += w @ curve(points[rim]) - curve(rest)
    return inside, rim, w, rest


def _tuck(points):
    """Two soft folds drawn towards the hip supporting the flower basket, in mm."""
    x, y, z = points.T
    # Work through the facing and the stitch rows as well as the jacket.
    # Roll outwards, fading at the sash, the armhole and the side seam.
    front = np.clip((-y - 49.) / 65., 0., 1.)
    line = z + .39 * x - 1192.
    low = np.exp(-((line + 32.) / 18.)**2 - ((x - 48.) / 74.)**2)
    high = np.exp(-((line - .17 * x) / 22.)**2 - ((x - 78.) / 61.)**2)
    return front * (4.2 * low + 3.2 * high)


def apply(ctx):
    """Run once after core.open_person(21, packed_rig), before export."""
    import core

    mesh = ctx.body.data
    if ctx.p.i != 21 or not mesh.shape_keys or len(mesh.vertices) != 35333:
        raise ValueError('Expected the packed R2 florist body with face shapes')
    points = core.vertices(ctx.body) * 1000.
    edges = np.empty((len(mesh.edges), 2), dtype=np.int32)
    mesh.edges.foreach_get('vertices', edges.ravel())
    inside, rim, w, rest = _patch(points, edges)

    # The old jaw shapes pull the folded tip much farther than the surrounding
    # skin. Carry each expression's boundary motion through the same patch.
    co = np.empty_like(points, dtype=np.float32)
    for key in mesh.shape_keys.key_blocks:
        key.data.foreach_get('co', co.ravel())
        movement = co[rim].astype(float) * 1000. - points[rim]
        co[inside] = (rest + w @ movement) * .001
        key.data.foreach_set('co', co.ravel())
    points[inside] = rest
    mesh.vertices.foreach_set('co', (points * .001).astype(np.float32).ravel())
    mesh.update()

    dress = ctx.object('Garments')
    p = core.vertices(dress).astype(float) * 1000.
    p[:, 1] -= _tuck(p)
    dress.data.vertices.foreach_set('co', (p * .001).astype(np.float32).ravel())
    dress.data.update()
    ctx.hook('blooms').apply(ctx)
