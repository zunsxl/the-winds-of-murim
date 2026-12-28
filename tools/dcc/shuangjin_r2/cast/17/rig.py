"""Seat the orchard carrier's chest cord and turned cuff once the load and hands have settled."""
import numpy as np

import garment as g
from hands import COLUMNS
from rig import place
from rig_weights import names_of


def _arc(a, b, c, d, count):
    """Evenly spaced sections between the knot and a shoulder rope."""
    t = np.linspace(0., 1., 65)[:, None]
    u = 1. - t
    p = a * u**3 + 3. * b * u**2 * t + 3. * c * u * t**2 + d * t**3
    length = g.lengths(p)
    at = np.linspace(0., length[-1], count)
    return np.stack([np.interp(at, length, x) for x in p.T], axis=1)


def _tie(ctx, names, worn):
    """Take both ends to the forward turns of the load ropes, passing over the raised right lapel."""
    def strand(name):
        # costume_ties.rope builds eight points per section and a cap at each end.
        return worn[names == name][:-2].reshape(-1, 8, 3).mean(axis=1)

    def turn(name, near):
        path = strand(name)
        return path[np.argmin(np.linalg.norm(path - near, axis=1))]

    tie = next(p for p in ctx.settings('costume')['garments'] if p.get('name') == 'Chest tie')
    path = strand(tie['name'])
    left = turn('Left load rope', path[0] + [0., -.007, .004])
    right = turn('Right load rope', path[-1] + [-.010, -.018, .020])
    knot = worn[names == 'Chest tie knot'].mean(axis=0) + [0., -.003, .004]
    k = round(tie['knot_at'] * (len(path) - 1))
    dx = (left[0] - knot[0]) / 3.
    a = _arc(knot, knot + [dx, -.008, -.003], left + [-dx, 0., -.010], left, k + 1)
    b = _arc(knot, knot + [.46 * (right[0] - knot[0]), -.008, -.003], right + [0., -.054, -.012],
             right, len(path) - k)
    return g.tube(tie['name'], 'Rope', np.vstack((a[::-1], b[1:])), tie['radius'], tie['colour']).v


def _cuff(v):
    """Extend the upper edge of the turned hem over the wrist seam. Keep the rolled lip and lining."""
    rings = v.reshape(-1, COLUMNS, 3)
    centres = rings.mean(axis=1)
    up = g.unit(centres[1] - centres[5])
    radial = g.unit(rings[1] - centres[1])
    top = g.step(.78, .975, radial @ g.unit(np.array([-.45, -.28, .84])))
    fade = g.step(5, 1, np.arange(5))
    rings[:5] += fade[:, None, None] * top[None, :, None] * (.006 * up + .001 * radial)
    return v


def weigh(ctx, rig, parts):
    cloth = next(p for p in parts if p.name == 'Garments')
    names = names_of(cloth)
    stance = rig.world()
    worn = cloth.posed(stance)
    worn[names == 'Chest tie'] = _tie(ctx, names, worn)
    cuff = names == 'cuff hem r'
    worn[cuff] = _cuff(worn[cuff])

    # Return the fitted cloth to bind space with its four existing weights.
    rows = np.flatnonzero(cuff | (names == 'Chest tie'))
    m = np.einsum('nk,nkij->nij', cloth.w[rows], stance[cloth.ids[rows]])
    cloth.v[rows] = np.linalg.solve(m[:, :3, :3], (worn[rows] - m[:, :3, 3])[:, :, None])[:, :, 0]
    place(cloth)
