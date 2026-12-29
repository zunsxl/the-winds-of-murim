"""Take up the tea factor's hanging silk under the bent left elbow."""

import numpy as np


def _ease(t):
    t = np.clip(t, 0., 1.)
    return t * t * (3. - 2. * t)


def _shape(points, edges):
    """Fit the bind pattern in mm, retaining the original elbow weights."""
    x, _, z = points.T
    # The long fold below the elbow turns inside out when the forearm
    # rotates across the body. Take up slack toward the back of the elbow,
    # stopping short of the piped cuff. Exclude the flared jacket skirt.
    along = _ease((x - 195.) / 85.) * _ease((400. - x) / 73.)
    below = _ease((1180. - z) / 225.)
    sleeve = _ease((z - 930.) / 55.) * _ease((x + z - 1160.) / 60.)
    fade = (along * below * sleeve)[:, None]
    p = points + fade * np.array([15., 18., 120.])

    # Round the turn into the adjoining panels without moving the seams
    # outside the fitted region.
    a, b = edges.T
    count = np.maximum(1, np.bincount(edges.ravel(), minlength=len(p)))[:, None]
    for _ in range(6):
        total = np.zeros_like(p)
        np.add.at(total, a, p[b])
        np.add.at(total, b, p[a])
        p += .6 * fade * (total / count - p)
    return p


def apply(ctx):
    import rig_skin
    import surface

    obj = ctx.object('Garments')
    names, piece = surface.pieces(obj)
    rows = np.flatnonzero(piece == names.index('Silk jacket'))
    if ctx.p.i != 5 or len(rows) != 9136 or obj.data.shape_keys:
        raise ValueError('Expected the packed tea factor jacket')
    local = np.full(len(obj.data.vertices), -1, dtype=int)
    local[rows] = np.arange(len(rows))
    tri = local[rig_skin.triangles(obj)]
    edges = rig_skin.edges(tri[(tri >= 0).all(axis=1)])
    points = np.empty((len(local), 3), 'f')
    obj.data.vertices.foreach_get('co', points.ravel())
    points[rows] = _shape(points[rows].astype('d') * 1000., edges) * .001
    obj.data.vertices.foreach_set('co', points.ravel())
    obj.data.update()
