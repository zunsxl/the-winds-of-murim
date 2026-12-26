"""Comb grouped locks around exposed sides, napes and knots.

The two centres for a head and its knot are measured separately, in
thousandths of height from the nose. Each fan uses the original sculpt
as its support surface, including the asymmetry of the hairline.
"""
import random

import numpy as np


# Depth and height of skull centre, minimum elevation over the ear,
# elevation at the gathering point, height clear of the hairpin or tie.
_HEAD = {
    4: (65, 46, 6, 44, 87),
    5: (76, 44, -13, 38, 82),
    10: (61, 37, 3, 41, 73),
    12: (72, 37, -12, 34, 69),
    13: (63, 39, -1, 42, 78),
    14: (83, 42, 0, 38, 82),
    15: (73, 42, -10, 33, 70),
    16: (62, 45, 4, 42, 79),
    18: (72, 43, 1, 39, 79),
    22: (65, 38, 1, 37, 72),
}

# Centre and radius of the exposed roll, cant, lowest height clear of
# the binding. The two combs in 18 stay clear of the entire upper knot.
_ROLL = {
    4: ((1, 122, 105), 25, 25, 94),
    5: ((-5, 145, 93), 33, -31, 84),
    10: ((0, 114, 100), 26, 12, 98),
    12: ((-3, 118, 92), 32, -19, 95),
    13: ((-2, 110, 99), 25, 28, 93),
    14: ((-3, 146, 113), 22, -36, 104),
    15: ((-2, 132, 102), 24, 19, 95),
    16: ((-2, 121, 123), 22, -22, 112),
}


def _cast(g, centre, direction, radius):
    """Sample each rail separately so it follows the cross-section."""
    result = []
    for ray in direction.reshape(-1, 3):
        start = g.origin + (centre + ray*radius)*g.unit
        distance = g.tree.ray_cast(start.tolist(), (-ray).tolist(), radius*g.unit)[3]
        result.append(-1. if distance is None else radius - distance/g.unit)
    return np.reshape(result, direction.shape[:-1])


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1.e-8)


def _lock(g, centre, ray, radius, width, lift, dye, lane, low, high, front=None):
    t = np.linspace(0., 1., len(ray))
    cross = _unit(np.cross(ray, np.gradient(ray, axis=0)))
    arch = np.sin(np.pi*t)
    span = width*.5*(.48 + .58*arch - .22*t)
    side = np.array([-1., 0., 1.])
    rays = _unit(ray[:, None, :] + cross[:, None, :] *
                 (span[:, None, None]*side[None, :, None]/radius))
    depth = _cast(g, np.array(centre), rays, radius*1.42)
    # A ray catching a pin, the adjacent bun or the ear can jump away
    # from its neighbours. Never bridge that gap with a ribbon.
    bad = np.min(depth, axis=1) < .54*radius
    bad |= np.max(np.abs(np.diff(depth, axis=1)), axis=1) > 3.4
    z = centre[2] + depth * rays[:, :, 2]
    bad |= ((z < low) | (z > high)).any(axis=1)
    if front is not None:
        bad |= np.min(centre[1] + depth*rays[:, :, 1], axis=1) < front
    if g.i == 4:
        # Thin horizontal pin emerging from the runner's roll.
        x = centre[0] + depth*rays[:, :, 0]
        y = centre[1] + depth*rays[:, :, 1]
        bad |= ((x < -17.) & (abs(y - 122.) < 4.) & (abs(z - 120.) < 4.)).any(axis=1)
    bad[1:] |= np.max(np.abs(np.diff(depth, axis=0)), axis=1) > 5.4
    # A thinner end can catch the near edge of a tie on only one rail.
    # Cut before the resulting sharp twist, even when all rays landed.
    slope = np.diff(depth, axis=1)/span[:, None]
    bad[1:] |= np.max(np.abs(np.diff(slope, axis=0)), axis=1) > .95
    start, stop = max(_runs(bad), key=lambda pair: pair[1]-pair[0])
    if stop - start < .55 * len(t):
        return
    rays, depth = rays[start:stop], depth[start:stop].copy()
    arch = np.sin(np.linspace(0., np.pi, len(depth)))[:, None]
    depth[1:-1] += .17*(depth[:-2] + depth[2:] - 2.*depth[1:-1])
    # Rounded cross-section, with both ends easing back into the hair.
    depth += (.09 + lift*arch*(1. - .35*abs(side)))
    points = centre + depth[:, :, None]*rays
    g.ribbon(g.origin + points*g.unit, dye, lane)


def _runs(skip):
    start = 0
    for i in np.flatnonzero(skip):
        yield start, i
        start = i + 1
    yield start, len(skip)


def _shade(dye, j):
    # Alternate warmer lit groups and darker separators. The shared
    # greyscale strand map multiplies both by its own fine highlights.
    if j%3 == 1:
        return dye
    shift = 37 if j%3 == 2 else 16
    return ''.join(f'{min(246,int(dye[i:i+2],16)+shift):02x}' for i in (0,2,4))


def _head(g, rng, dye):
    y, z, ear, peak, top = _HEAD[g.i]
    t = np.linspace(0., 1., 15)
    for s in (-1, 1):
        for j in range(16):
            # Sweep around the ear, following the pull towards the tie.
            w = (j + rng.uniform(.18, .83))/16.
            az = (rng.uniform(-38., -27.) - 11.*w)*(1.-t) + (rng.uniform(39., 48.) - 17.*w)*t
            el = (ear + 8. + 35.*w)*(1.-t) + (peak - 15. + 22.*w)*t
            el -= (rng.uniform(10., 16.) - 4.*w)*np.sin(np.pi*t)
            _lock(g, (0., y, z), _directions(s, az, el), 54., rng.uniform(4.1, 7.1),
                  rng.uniform(.8, 1.65), _shade(dye,j), int(j % 3 != 0), 17, top,
                  front={14: 55., 16: 39., 22: 44.}.get(g.i))

        if g.i in (5, 12, 13, 15, 18):
            # Hair folded back horizontally from the middle part.
            for j in range(11):
                w = (j+rng.uniform(.1,.85))/11.
                az = (-68.+8.*w)*(1.-t) + (12.-16.*w)*t
                el = (31.+28.*w)*(1.-t) + (ear+13.+33.*w)*t
                el -= (9.-3.*w)*np.sin(np.pi*t)
                _lock(g,(0.,y,z),_directions(s,az,el),54.,rng.uniform(4.8,7.7),
                      rng.uniform(.91,1.49),_shade(dye,j),1,ear,top)

        for j in range(15):
            # The loose hair of 22 falls down the back. Bound styles
            # gather upwards, with progressively tighter inner locks.
            w = (j + rng.uniform(.12, .88))/15.
            az = (31. + 59.*w) + (16. + rng.uniform(-3., 4.))*(1.-w)*t
            az -= (4. - 2.*w)*np.sin(np.pi*t)
            el = (-33. - 12.*w + rng.uniform(-4., 4.))*(1.-t) + (peak - 7.*w)*t
            az += rng.uniform(-2., 2.)*np.sin(2*np.pi*t)
            rays = _directions(s, az, el)
            if g.i == 22:
                rays = rays[::-1]
            _lock(g, (0., y, z), rays, 55., rng.uniform(5.8, 8.9),
                  rng.uniform(1., 1.72), _shade(dye,j), int(j % 4 != 1), -6, top)


def _directions(sign, azimuth, elevation):
    a, e = np.radians(azimuth), np.radians(elevation)
    return np.column_stack((sign*np.cos(a)*np.cos(e), np.sin(a)*np.cos(e), np.sin(e)))


def _knot(g, rng, dye):
    centre, radius, tilt, floor = _ROLL[g.i]
    t = np.linspace(0., 1., 14)
    angle = np.radians(tilt)
    x = np.array([np.cos(angle), np.sin(angle), 0.])
    y = np.array([-np.sin(angle), np.cos(angle), 0.])
    for j in range(22):
        spread = (j + rng.uniform(.18, .82))/22.
        lat = np.radians((spread - .5)*133. + 13.*(t-.5))
        a = np.radians(-68. + 175.*t + rng.uniform(-7., 7.))
        rays = np.sin(lat)[:, None]*x + (np.cos(lat)*np.sin(a))[:, None]*y
        rays[:, 2] = np.cos(lat)*np.cos(a)
        _lock(g, centre, rays, radius, rng.uniform(4.7, 6.8), rng.uniform(1., 1.8),
              _shade(dye,j), int(j % 3 != 0), floor, 160., front={5: 121., 14: 136.}.get(g.i))


def _fall(g, rng, dye):
    # The unbound silver lengths turn over the shoulders of 22. Cast
    # from behind with a distant centre so the lower ends stay nearly
    # parallel, and shorten the outer ones to the scalloped hem.
    t = np.linspace(0., 1., 18)
    for j in range(19):
        u = 2.*(j + rng.uniform(.17, .83))/19. - 1.
        root = rng.uniform(10., 24.)
        end = rng.uniform(-88., -81.) + 21.*abs(u)**3
        wave = rng.uniform(.7, 2.)*np.sin(2*np.pi*t + rng.uniform(-1., 1.))
        x = 33.*u + 1.5*t + wave + 1.8*u*np.sin(2.*np.pi*t + 2.)
        z = root + (end - root)*t
        rays = _unit(np.column_stack((x, np.full_like(x, 260.), z+27.)))
        _lock(g, (0., -140., -27.), rays, 260., rng.uniform(5., 7.9),
              rng.uniform(.95, 1.52), dye, int(j % 3 != 1), -89., 27.)


def add(groom):
    from groom import SCALP
    if groom.i not in SCALP or groom.i not in _HEAD:
        return
    dye = SCALP[groom.i][-1]
    rng = random.Random(2821 + groom.i)
    # Isolate tint draws in ribbon from the beard and eyebrow variations.
    state = groom.rng.getstate()
    start = len(groom.verts)
    try:
        _head(groom, rng, dye)
        if groom.i in _ROLL:
            _knot(groom, rng, dye)
        if groom.i == 22:
            _fall(groom, rng, dye)
            groom.follow.update(range(start, len(groom.verts)))
    finally:
        groom.rng.setstate(state)
