"""Calmer dyes and wear for the new garments and props, as "finish" in surface.json says, and two cures for the face.

The painted lock lies over the mended pit in the right cheek. Taking the lock away drags the mended point 4 mm and folds
its fan of skin, so the skin is laid smooth again. The tear line follows the lid's rim and shines through where the lids
have closed, so it sinks behind them. Both wait until the garments are done: the cloth settles on the body as it stood,
and the left hand finds the same place on the sword.
"""
import numpy as np

import core
import setin_dye

# Seen from the person's right: where the mended point ends up on the chart, and how far around it the skin is laid anew.
TURN, AT, RADIUS = -50., (90., 115.), 11.
SINK = .0005                                    # how far the tear line goes behind the closed lids, m


def dress(ctx):
    setin_dye.dress(ctx)
    if 'eased' not in ctx.body.data:
        ctx.body.data['eased'] = True
        cheek(ctx)
        lids(ctx.object('Eyes').data)


def cheek(ctx):
    import face_chart as fc
    mesh, v = ctx.body.data, core.vertices(ctx.body)
    mesh.calc_loop_triangles()
    tri = np.empty(3*len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('vertices', tri)
    tri, near = tri.reshape(-1, 3), spot(fc, fc.pinned(ctx.p), v)
    shift = even(v, tri, near) - v
    if mesh.shape_keys:
        for block in mesh.shape_keys.key_blocks:
            block.data.foreach_set('co', (places(block) + shift).astype('f').ravel())
    mesh.vertices.foreach_set('co', (v + shift).astype('f').ravel())
    mesh.update()
    far = np.linalg.norm(shift, axis=1)*1000.
    print(f'SURFACE 16 cheek laid smooth: {int(near.sum())} points, {far.max():.1f} mm at most', flush=True)


def lids(mesh):
    """In a blink the globe and its film only move back. What also moves up or down is the tear line and the eye's corner."""
    wet = np.zeros(len(mesh.vertices), '?')
    for face in mesh.polygons:
        if mesh.materials[face.material_index].name.startswith('M_SJ2_EyeWet'):
            wet[list(face.vertices)] = True
    keys = mesh.shape_keys
    rest = places(keys.reference_key)
    for block in keys.key_blocks:
        if block.name.startswith('eyeBlink'):
            co = places(block)
            line = wet & (np.hypot(*(co - rest)[:, ::2].T) > 2e-5)
            co[line, 1] += SINK
            block.data.foreach_set('co', co.ravel())
            print(f'SURFACE 16 {block.name}: {int(line.sum())} points of the tear line go {SINK*1000.:.1f} mm in', flush=True)


def places(block):
    co = np.empty(3*len(block.data), 'f')
    block.data.foreach_get('co', co)
    return co.reshape(-1, 3)


def spot(fc, head, v):
    q = fc.turned(head.to_chart(v), TURN)
    near = np.linalg.norm(q[:, :2] - AT, axis=1) < RADIUS
    return near & (q[:, 2] < np.median(q[near, 2][q[near, 2] < 60.]) + 2.*RADIUS)


def even(v, tri, near):
    """The places of the `near` points on the smoothest skin that joins the untouched skin around them."""
    ring = tri[near[tri].any(1)]
    ring = tri[np.isin(tri, ring).any(1)]                              # the bend of a point needs two rings of neighbours
    keep, small = np.unique(ring, return_inverse=True)
    small, free, x = small.reshape(-1, 3), near[keep], v[keep].astype('d')
    edges = np.unique(np.sort(np.stack((small, np.roll(small, -1, 1)), -1).reshape(-1, 2), 1), axis=0)
    a, b = edges.T

    def rest(weight):
        lay = np.zeros((len(x), len(x)))
        lay[a, b] = lay[b, a] = -weight
        lay[np.arange(len(x)), np.arange(len(x))] = -lay.sum(1)
        return lay

    def solve(lay):
        x[free] = np.linalg.solve(lay[np.ix_(free, free)], -lay[np.ix_(free, ~free)] @ x[~free])

    # First every point between its neighbours, which undoes any fold. Then the bend of the cheek runs on through the
    # patch: distances come from the unfolded skin, so that the uneven triangles do not make a dent of their own.
    solve(rest(np.ones(len(a))))
    side = np.maximum(np.linalg.norm(x[a] - x[b], axis=1), 2e-4)
    lay = rest(1./side)
    area = np.bincount(a, side*side, len(x)) + np.bincount(b, side*side, len(x))
    solve(lay @ (lay/area[:, None]))
    out = v.astype('d').copy()
    out[keep] = x
    return out
