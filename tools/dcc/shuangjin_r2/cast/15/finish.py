"""Fit the Instructor's topknot binding and tuck the right trouser into its wrap."""
import numpy as np


def binding(body):
    import garment as g

    # The bun tilts back. Measure along its axis in mm, every 15 degrees
    # from the nape, drawing the top edge down beneath each end of the pin.
    tilt = np.radians(43.)
    axis = np.array([0., np.sin(tilt), np.cos(tilt)])
    centre = np.array([-5., 82., 1756.])
    hems = np.array([
        [-10, -5, -2, -2, -6, -20, -22, -22, -21, -21, -21, -21,
         -21, -20, -20, -20, -21, -22, -23, -22, -16, -11, -10, -11],
        [9, 7, 8, 10, 12, 0, -11, -9, -4, -1, 1, 2,
         4, 5, 4, 2, -2, -6, -1, 12, 14, 9, 8, 9],
    ])
    samples = 4
    columns = samples * hems.shape[1]
    a = np.linspace(-np.pi, np.pi, columns, endpoint=False)
    lo, hi = g.resample(np.pad(hems, ((0, 0), (1, 2)), mode='wrap'), [0, 1], 1 + np.arange(columns) / samples)
    radial = np.stack([np.sin(a), -np.cos(a) * axis[2], np.cos(a) * axis[1]], axis=1)

    # Move the crease across the width of the wrap. Cast from inside the knot
    # so the ribbon follows the binding instead of either projecting pin.
    t = np.array([0., .09, .22, .36, .43, .48, .55, .66, .81, .93, 1.])[:, None]
    fold = .11 * np.sin(a + .4) + .045 * np.sin(3 * a)
    h = lo + (hi - lo) * (t + 4 * t * (1. - t) * fold)
    origin = (centre + h[..., None] * axis) * .001
    direction = np.broadcast_to(radial, origin.shape)
    skin = body.tree(body.faces(body.v[:, 2] > 1.66))
    hits, _ = skin.ray(origin.reshape(-1, 3), direction.reshape(-1, 3), .055)
    radius = g.dot(hits.reshape(origin.shape) - origin, direction)
    if not np.isfinite(radius).all():
        raise ValueError('Binding misses the topknot')
    # Pull the weave taut across the small dents in the old sculpt.
    radius = .5 * radius + .25 * (np.roll(radius, 1, 1) + np.roll(radius, -1, 1))
    # Cloth profile in millimetres, measured from scalp edge to bun edge.
    rise = np.array([.85, 1.35, 1.4, 1., .75, 1.55, 1.9, 1.6, 1.15, 1.1, .65])
    p = origin + direction * (radius + .001 * (rise[:, None] + .22))[..., None]
    p = g.lie(p, skin, .00055, passes=2)
    # Fold both selvedges back beneath the old binding. This is a tight
    # strap with tucked edges, so it needs no separate hanging lining.
    base = hits.reshape(origin.shape) - .001 * direction
    p = np.concatenate((base[:1], p, base[-1:]))
    dye = g.paint(p, '662C31', mottle=.08, wear=.08)
    ribbon = g.ring_sheet('Topknot binding', 'Hemp', p, dye, thick=.00045, wear=.28, inner=False, kind='strap')
    # Even the stretched corner at LOD2 needs 100 px/cm. Negative U excludes
    # the large drape normals from this narrow strip.
    ribbon.uv *= 1.9
    ribbon.uv[..., 0] -= ribbon.uv[..., 0].max() + .01
    # The binding and the pin are weighted entirely to the head.
    weight = np.zeros(len(body.names))
    weight[body.col['head']] = 1.
    return g.rigid(ribbon, weight)


def tuck_trouser(cloth):
    import core
    import garment as g
    import surface

    # The right wrap slopes down to 254 mm in front, below the 258 mm
    # trouser hem. Lengthen the front and draw it inside the wrap, fading
    # out toward the full folds above the calf and the higher rim behind.
    names, piece = surface.pieces(cloth)
    v = core.vertices(cloth)
    leg = piece == names.index('Trouser leg_r')
    cuff = v[leg]
    tuck = g.step(.300, .258, cuff[:, 2]) * g.step(.125, .080, cuff[:, 1])
    cuff[:, :2] += ([-.063, .065] - cuff[:, :2]) * (.045 * tuck[:, None])
    cuff[:, 2] -= .014 * tuck
    v[leg] = cuff
    cloth.data.vertices.foreach_set('co', v.astype('f').ravel())
    cloth.data.update()


def apply(ctx):
    import hands

    body = hands.Flesh(ctx)
    cloth = hands.merge(ctx, body, [binding(body)])
    cloth.data.rename(cloth.name, mode='ALWAYS')
    tuck_trouser(cloth)
