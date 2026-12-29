"""Shape the creel's pull in the smock instead of ending the fold tile across the chest."""
import numpy as np

CLIPS = ('Idle', 'Walk', 'Raise')


def tension(points):
    """Short rolls above and below the diagonal rope, in bind millimetres."""
    x, y, z = points.T
    def roll(at, slope, centre, reach, width):
        along = (x - centre) / reach
        across = (z - at + slope * (x - centre)) / width
        return np.exp(-along**2 - across**2)

    press = 3.8 * roll(1265, .56, 88, 70, 22) + 2.6 * roll(1341, .53, 117, 54, 16)
    crease = 2.8 * roll(1298, .48, 103, 65, 17) + 2.1 * roll(1180, -.42, -99, 53, 18)
    fade = np.clip((-y - 21) / 40, 0., 1.) * np.clip((170. - np.abs(x)) / 38., 0., 1.)
    return (press - crease) * fade * np.clip((z - 1110.) / 56., 0., 1.)


def apply(ctx):
    import core
    import costume_seams
    import strip
    import surface

    obj = ctx.object('Garments')
    mesh = obj.data
    names, piece = surface.pieces(obj)
    smock = piece == names.index('Smock body')
    points = core.vertices(obj)
    _, vertex, _ = core.corners(mesh)
    layer = mesh.uv_layers['Detail'].uv
    uv = np.empty((len(vertex), 2), 'f')
    layer.foreach_get('vector', uv.ravel())
    mesh.calc_loop_triangles()
    corners = np.empty((len(mesh.loop_triangles), 3), 'i')
    mesh.loop_triangles.foreach_get('loops', corners.ravel())
    # Each chart shares a position and a detail coordinate at every joined corner.
    # Select the front panel at the sternum without relying on polygon numbers.
    patch = corners[smock[vertex[corners]].all(1) & (uv[corners, 0] > 0).all(1)]
    nodes, index = np.unique(np.column_stack((vertex, uv)), axis=0, return_inverse=True)
    charts = strip.islands(len(nodes), index[patch])
    seed = patch.ravel()[np.linalg.norm(points[vertex[patch.ravel()]] - [0., -.125, 1.23], axis=1).argmin()]
    front = charts[index] == charts[index[seed]]
    if front[corners].any(1).sum() != 2047 or not np.all(front[corners].all(1) == front[corners].any(1)):
        raise ValueError('Unexpected smock panel')
    # Shift by whole periods to preserve the weave and all scale and direction.
    uv[front, 0] -= 2 * costume_seams.period('Hemp')
    layer.foreach_set('vector', uv.ravel())
    points[smock, 1] += .001 * tension(points[smock] * 1000.)
    mesh.vertices.foreach_set('co', points.astype('f').ravel())
    mesh.update()
    ctx.hook('apron').apply(ctx)
    ctx.hook('grip').apply(ctx, CLIPS)
