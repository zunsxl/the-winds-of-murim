"""Loosely wound working topknots: uneven coils laid over each other.

The knot is a rounded core under a stack of bands. Each band follows a small
circle with its own tilt, width and height, so none of them line up into a
spiral. Short lifted bands are the ends of locks, which cards then carry on.
Directions are (side, up, along the knot). Heights are thousandths of stature.
"""
from math import pi

import numpy as np

from figure import step

# axis, polar angle from it, half width, rise, base, start, span
BANDS = {
    20: (((.20,.12,1.), 2.02, .23, 4.4, .0, 3.3, 5.6),
         ((-.30,.10,1.), 1.62, .27, 5.8, .3, 1.1, 5.2),
         ((.26,-.30,1.), 1.24, .24, 5.4, .8, 4.6, 5.0),
         ((-.22,.34,1.), .84, .27, 6.2, .6, 2.3, 5.1),
         ((1.,.45,.12), 1.44, .23, 5.0, 2.2, -1.05, 2.1),
         ((1.,-.62,-.1), 1.86, .19, 4.6, 1.2, -.9, 1.8),
         ((.35,1.,-.22), 1.30, .18, 4.2, 1.4, -.55, 1.5)),
    23: (((-.22,.2,1.), 1.72, .27, 4.6, .0, 2.0, 5.3),
         ((.30,-.2,1.), 1.26, .25, 4.6, .5, 5.1, 4.8),
         ((-.16,-.35,1.), .82, .27, 4.8, .5, .6, 4.9),
         ((1.,-.35,.2), 1.52, .24, 4.4, 1.6, -1.1, 2.0),
         ((1.,.60,-.1), 1.24, .23, 4.4, 1.5, -1.0, 2.0),
         ((.3,1.,.1), 1.78, .20, 4.0, 1.4, -.7, 1.6)),
}
# Loose ends: turn and polar angle of the root, heading along the turn and
# towards the tip, length over the knot, lift, and length of the strands.
ENDS = {
    20: ((.25,1.25,.8,.7,.50,4.6,17.), (.95,1.05,.5,.9,.42,4.2,14.), (1.45,1.50,-.5,.5,.46,3.6,17.),
         (2.05,1.10,.9,.5,.52,4.8,18.), (2.75,1.42,.6,.9,.44,4.2,15.), (3.5,1.15,.9,.3,.48,4.4,17.),
         (4.25,1.35,-.6,.9,.46,4.0,19.), (4.9,1.00,.7,.8,.40,4.6,16.), (5.6,1.40,.8,.6,.50,4.2,17.),
         (1.75,1.70,.3,-.6,.40,3.6,13.), (.65,1.65,-.4,-.6,.40,3.6,14.), (2.5,1.70,.5,-.5,.40,3.6,13.),
         (1.2,.42,.4,-.9,.40,4.0,14.), (4.1,.38,.8,-.6,.38,3.8,13.)),
    23: ((.15,1.45,.15,-.8,.46,5.2,28.), (.50,1.35,.2,-.8,.44,4.8,24.), (.95,1.30,-.3,-.6,.38,4.2,17.),
         (1.75,1.25,.4,-.5,.38,4.0,14.), (2.25,1.35,.3,-.7,.44,4.8,18.), (2.70,1.40,-.2,-.8,.44,5.0,25.),
         (3.10,1.50,-.2,-.8,.46,5.2,28.), (3.7,1.25,.5,-.7,.42,4.6,24.), (4.25,1.10,.7,-.5,.42,4.6,21.),
         (4.75,1.30,-.4,-.8,.44,4.8,23.), (5.35,1.15,.6,-.7,.42,4.6,22.), (5.85,1.30,.3,-.8,.44,4.8,26.),
         (.9,.45,.8,-.6,.38,4.2,14.), (3.9,.40,.9,-.4,.38,4.2,14.), (2.1,.7,.6,.6,.38,4.2,13.)),
}


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def heading(turn, polar):
    """Unit vectors at a point: outwards, along the turn, towards the tip."""
    s, c = np.sin(polar), np.cos(polar)
    out = np.array([s*np.cos(turn), s*np.sin(turn), c])
    round_ = np.array([-np.sin(turn), np.cos(turn), 0.])
    return out, round_, np.array([-c*np.cos(turn), -c*np.sin(turn), s])


def _stack(i):
    """Axis, two vectors across it, polar angle, half width, rise, base, start, span, lift."""
    rows = []
    for axis, at, wide, rise, base, start, span in BANDS[i]:
        a = _unit(np.array(axis, float))
        ref = np.array([1., 0., 0.]) if abs(a[2]) > .7 else np.array([0., 0., 1.])
        e = _unit(ref - a*(ref @ a))
        rows.append((a, e, np.cross(a, e), at, wide, rise, base, start, span, 0.))
    for k, (turn, polar, along, tip, span, lift, _) in enumerate(ENDS[i]):
        out, r, t = heading(turn, polar)
        way = _unit(along*r + tip*t)
        rows.append((_unit(np.cross(out, way)), out, way, pi/2., .19 + .03*(k % 3), 2.4, 1.8, 0., span, 1.5*lift))
    return rows


def layers(i, d):
    """The band on top at each direction: number, height, place in it, cover of the next."""
    shape = d.shape[:-1]
    turn, polar = np.arctan2(d[..., 1], d[..., 0]), np.arccos(np.clip(d[..., 2], -1., 1.))
    # Hair drawn up from the tie, in locks of uneven width.
    lobe = 4.5*turn + .5*np.sin(2.*turn + i) + .35*np.sin(3.*turn + 1.) + .5*polar
    cross = np.sin(lobe)
    top = 1.7*np.sqrt(abs(cross)) + 1.
    which, place, along = np.full(shape, -1), 1.-abs(cross), polar.copy()
    across = turn*22.
    under = np.full(shape, -9.)
    for k, (a, e, w, at, wide, rise, base, start, span, lift) in enumerate(_stack(i)):
        phi = np.mod(np.arctan2(d @ w, d @ e) - start + .4, 2.*pi) - .4
        t = phi/span
        off = np.arccos(np.clip(d @ a, -1., 1.)) - at
        if lift:
            # Narrows to a point and leaves the knot.
            half = wide*(1.05 - .58*np.clip(t, 0., 1.)**1.3)
            high = base + lift*np.clip(t, 0., 1.)**2
            ends = step(-.12, .22, t) * step(1.03, .88, t)
        else:
            off = off + .075*np.sin(2.*phi + 1.7*k + i) + .035*np.sin(5.*phi + k)
            half = wide*(1. + .24*np.sin(1.5*phi + 2.1*k) + .1*np.sin(4.*phi + k))
            half = half*(.45 + .55*step(0., .16, t)*step(1., .84, t))
            high = base
            ends = step(0., .1, t) * step(1., .9, t)
        u = off/half
        h = (high + rise*np.sqrt(np.clip(1.-u*u, 0., 1.)))*ends
        h = np.where((abs(u) < 1.) & (ends > 0.), h, -9.)
        over = h > top
        under = np.where(over, top, np.maximum(under, h))
        top = np.where(over, h, top)
        which = np.where(over, k, which)
        place = np.where(over, abs(u), place)
        across = np.where(over, off*28. + 40.*(k+1), across)
        along = np.where(over, phi, along)
    return which, top, place, across, along, top-under


def rise(i, turn, polar):
    s = np.sin(polar)
    d = np.stack((s*np.cos(turn), s*np.sin(turn), np.cos(polar)), -1)
    return layers(i, d)[1]


def strands(i, turn, polar):
    """Lock tone, fine tone and how deep in a crease, for the maps."""
    s = np.sin(polar)
    d = np.stack((s*np.cos(turn), s*np.sin(turn), np.cos(polar)), -1)
    which, _, place, across, along, clear = layers(i, d)
    rng = np.random.default_rng(419*i)
    total = []
    for low, high, n in ((.5, 1.7, 5), (2.2, 6., 9)):
        wave = 0.
        for _ in range(n):
            wave = wave + np.sin(rng.uniform(low, high)*across + rng.uniform(-1.4, 1.4)*np.sin(along + rng.uniform(0., 6.3))
                                 + rng.uniform(-.9, .9)*along + rng.uniform(0., 6.3))
        total.append(wave/(.87*n**.5))
    # Each lock has its own shade, and closes where it passes under another.
    shade = .5*np.sin(2.7*which + i)
    open_ = np.sqrt(np.clip(1.-place**2, 0., 1.)) * step(-.1, 1.1, clear)
    return total[0], total[1], shade, open_


def paths(i, rng):
    """Cards that lie along the coils: (turn, polar) at each step, and the lane."""
    stack = _stack(i)
    for k in range(66):
        a, e, w, at, wide, _, _, start, span, lift = stack[k % len(BANDS[i])]
        arc = min(span*.7, rng.uniform(.7, 1.5))
        p0 = start + rng.uniform(.08, .9)*max(.1, span-arc)
        off = rng.uniform(-.62, .62)*wide
        drift = rng.uniform(-.2, .2)*wide
        t = np.linspace(0., 1., 11)
        phi, theta = p0 + arc*t, at + off + drift*t
        theta = theta - .075*np.sin(2.*phi + 1.7*(k % len(BANDS[i])) + i)
        d = (np.cos(theta)[:, None]*a + np.sin(theta)[:, None]
             * (np.cos(phi)[:, None]*e + np.sin(phi)[:, None]*w))
        yield np.arctan2(d[:, 1], d[:, 0]), np.arccos(np.clip(d[:, 2], -1., 1.)), k % 4 == 3


def ends(i):
    """Root direction, heading and lengths of each loose end."""
    for turn, polar, along, tip, span, lift, reach in ENDS[i]:
        out, r, t = heading(turn, polar)
        yield out, _unit(along*r + tip*t), span, lift, reach
