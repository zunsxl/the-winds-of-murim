"""Seat the two outer nape flyaways in Hua Yan's opaque hair mass."""
import numpy as np


def tuck(points, tri, uv, mat):
    """Adjust the rear cards in place in Blender metres, before posing."""
    # The third strip of the alpha sheet is also used at the temples and
    # centre back. Select by position as well as strip, never by mesh ID.
    u = uv[..., 0]
    cards = (mat == 5) & ((u > .50) & (u < .75)).all(axis=1)
    ids = np.unique(tri[cards])
    x, y, z = points[ids].T
    ids = ids[(abs(x) > .046) & (y > .067) & (z > 1.35)]
    if len(ids) != 24 or not np.all(mat[np.isin(tri, ids).any(1)] == 5):
        raise ValueError('Unexpected outer nape card layout')
    # Four rows per side. Preserve the fall below the shoulder and tuck
    # the top edge just behind the measured, asymmetric hair envelope.
    x, _, z = points[ids].T
    t = np.clip((z - 1.35) / .126, 0., 1.)
    weight = t * t * (3. - 2. * t)
    points[ids, 0] += weight * np.where(x < 0., .019, -.021)
    points[ids, 1] -= weight * np.where(x < 0., .018, .025)
    return points
