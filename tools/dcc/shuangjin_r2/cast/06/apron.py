"""Give the oilcloth room over the tip of the left smock skirt."""
import numpy as np


def lift(points):
    """Forward displacement in metres, fading to zero on both apron faces."""
    offset = (points - (.014, -.186, .835)) / (.033, .015, .034)
    return .00165 * np.maximum(0., 1. - np.sum(offset ** 2, axis=1)) ** 2


def apply(ctx):
    import core
    import surface

    obj = ctx.object('Garments')
    names, piece = surface.pieces(obj)
    apron = piece == names.index('Oilcloth apron')
    points = core.vertices(obj)
    move = lift(points[apron])
    if np.count_nonzero(move) != 22:
        raise ValueError('Expected the packed fish seller apron')
    points[apron, 1] -= move
    obj.data.vertices.foreach_set('co', points.astype('f').ravel())
    obj.data.update()
