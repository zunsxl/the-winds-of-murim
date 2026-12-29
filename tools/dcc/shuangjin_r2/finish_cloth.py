"""Final dye, wear and compression at the elbows of packed R2 clothes.

The cloth already has seams, pleats, print and a variation in the thread.
Move the median of a cut piece to the dyer's swatch in Lab, preserving that
variation. Work marks and small gathers travel with the cloth. All distances
in cast/NN/cloth.json refer to millimetres in the bind pose.
"""
import numpy as np

import surface_palette as palette


def tint(rgb, swatch):
    c = palette.lab(rgb)
    # Keep the value range of the old dye, including the woven pattern.
    return palette.from_lab(c - np.median(c, axis=0) + palette.lab(palette.linear(swatch)))


def stroke(points, start, end, radius):
    """A hand or fold brushing over the cloth, with a soft edge and a lighter trailing end."""
    v = (np.asarray(end) - start) / radius
    p = (points - start) / radius
    t = np.clip((p @ v) / max(v @ v, 1e-9), 0., 1.)
    r2 = np.sum((p - v * t[:, None])**2, axis=1)
    return np.maximum(0., 1. - r2)**2 * (1. - .45 * t)


def dye(points, rgba, names, piece, recipe):
    """Match whole piece names. Ignore unrelated pieces, including the gear."""
    out = rgba.copy()
    for label, swatch in recipe['swatches'].items():
        mask = np.isin(piece, [i for i, name in enumerate(names) if name == label])
        if not mask.any():
            raise ValueError(f'Cloth has no {label}')
        out[mask, :3] = tint(rgba[mask, :3], swatch)
    for mark in recipe.get('marks', []):
        mask = np.isin(piece, [i for i, name in enumerate(names) if name == mark['piece']])
        strength = stroke(points[mask], mark['from'], mark['to'], mark['radius'])
        if not np.any(strength > 0.):
            raise ValueError(f"Mark misses {mark['piece']}")
        worn = palette.lab(out[mask, :3]) + strength[:, None] * mark['lab']
        out[mask, :3] = palette.from_lab(worn)
        out[mask, 3] += strength * mark['wear'] * (1. - out[mask, 3])
    return out


def sleeve(points, shoulder, elbow, wrist, depth):
    """Soft diagonal gathers in the inside bend. Fade to zero at the cuff and underarm.

    Use the same continuous offset for stitches, ties and the cloth beneath them.
    A wide soft roll behind two shorter creases breaks the regular line of the sleeve.
    """
    axis = wrist - shoulder
    axis /= np.linalg.norm(axis)
    p = points - elbow
    along = p @ axis
    radial = p - along[:, None] * axis
    r = np.linalg.norm(radial, axis=1)
    outward = radial / np.maximum(r[:, None], 1.)
    # The arm bends towards the front (-Y) in the working stance.
    front = np.clip((.8 - outward[:, 1]) / 1.8, 0., 1.)
    u = along + .23 * radial[:, 2] + .12 * radial[:, 1]
    fade = np.clip((138. - np.abs(along)) / 48., 0., 1.) * np.clip((131. - r) / 35., 0., 1.)
    fold = (np.exp(-((u + 49.) / 22.)**2) + .8 * np.exp(-((u - 43.) / 18.)**2)
            + .42 * np.exp(-((along - .25 * radial[:, 2] + 5.) / 14.)**2))
    return outward * (depth * front * fade * fold)[:, None]


def apply(ctx):
    import core
    import surface

    recipe = ctx.settings('cloth')
    if not recipe:
        return
    obj = ctx.object('Garments')
    mesh = obj.data
    names, piece = surface.pieces(obj)
    points = core.vertices(obj).astype('d') * 1000.
    attr = mesh.color_attributes['Dye'].data
    rgba = np.empty((len(points), 4), 'f')
    attr.foreach_get('color', rgba.ravel())
    colour = dye(points, rgba, names, piece, recipe)
    attr.foreach_set('color', colour.ravel())
    delta = np.zeros_like(points)
    for side, depth in recipe.get('gathers', {}).items():
        joints = [np.array(ctx.arm.data.bones[part + '_' + side].head_local) * 1000.
                  for part in ('upperarm', 'lowerarm', 'hand')]
        delta += sleeve(points, *joints, depth)
    if np.any(delta):
        if mesh.shape_keys:
            raise ValueError('The cloth has expression keys')
        mesh.vertices.foreach_set('co', ((points + delta) * .001).astype('f').ravel())
    mesh.update()
    ctx.notes['cloth'] = {'dyed': int(np.any(rgba != colour, axis=1).sum()),
                          'gather_mm': round(float(np.linalg.norm(delta, axis=1).max()), 2)}
    return ctx.notes['cloth']
