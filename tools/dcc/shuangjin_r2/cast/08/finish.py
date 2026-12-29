"""Turn the cook's two cloth ties and ease the pinched apron hem."""
import numpy as np


def shape(points, labels):
    """Bind millimetres. Each offset also moves the attached row of loose threads."""
    out = points.copy()
    for tail, side, end in ((1, 1, 989.), (2, -1, 1021.)):
        here = np.char.startswith(labels, f'Sling knot tail {tail}')
        x, _, z = points[here].T
        bend = np.clip((end + 59. - z) / 58., 0., 1.)
        bend = bend**2 * (3. - 2. * bend)
        across = np.clip((side * x - (55. if tail == 1 else 46.)) / 15., -1., 1.)
        # The long end turns out, the short one folds back at a different angle.
        out[here, 1] -= bend * (6. + side * 4. * across)
        out[here, 2] += bend * (3. * across - 3.5)
        out[here, 0] += bend * (side * 3. - 1.8 * across)
    here = np.char.startswith(labels, 'Long apron')
    for centre, move in (((-177, -124, 408), (1., -3., -7.)),
                         ((205, -108, 402), (9., -2., -2.))):
        delta = points[here] - centre
        fall = np.exp(-np.sum((delta / [29., 26., 49.])**2, axis=1))
        out[here] += fall[:, None] * move
    return out


def apply(ctx):
    import core
    import surface

    obj = ctx.object('Garments')
    names, piece = surface.pieces(obj)
    points = core.vertices(obj).astype('d')
    changed = shape(points * 1000., np.asarray(names)[piece])
    obj.data.vertices.foreach_set('co', (changed * .001).astype('f').ravel())
    obj.data.update()
