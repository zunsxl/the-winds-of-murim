"""Close-range pigment and corneal relief on each resident's measured lids.

This operates on the same 256-unit projection as cornea.paint. Details use
continuous coordinates so atlas seams and changes in sample density do not
move the pupils or break up an iris.
"""
import numpy as np

import cornea
from figure import step


def _ring(rng, angle, count):
    """Smoothly sample an irregular band of pigment around a closed ring."""
    knots = rng.uniform(-1., 1., count)
    q = angle * (count / (2. * np.pi))
    j = np.floor(q).astype(int)
    w = step(0., 1., q - j)
    return knots[j % count]*(1. - w) + knots[(j+1) % count]*w


def _iris(i, side, u, v, top):
    # Paired eyes share pupil size, pigmentation and incident light. Each
    # has its own irregular radial bundles and scalloped collarette.
    rng = np.random.default_rng(236819 + 2*i + side)
    radius = np.hypot(u, v)
    angle = np.arctan2(v, u)
    pupil = .386 + .027*np.sin(i*1.73)
    stroma = _ring(rng, angle, 15)
    angle += .034*_ring(rng, angle, 9) + .064*(radius-.62)*stroma
    fringe = _ring(rng, angle, 43)
    arc = radius - (.563 + .051*stroma + .033*fringe)
    bundles = _ring(rng, angle, 67)
    tips = _ring(rng, angle-.033*arc, 119)
    pattern = (6.*stroma + 7.*bundles + 4.*tips) * step(.98, .75, radius)
    pattern += 10.*np.exp(-(arc/.059)**2) * (.66 + fringe)
    # Warm transmitted light below the lid, then the outer limbal ring.
    tone = 1. + .071*np.cos(2.31*i)
    amber = .664 + .051*np.sin(.74*i)
    light = step(-.37, .62, v+.09*u)
    lift = 42. + 37.*light + pattern
    iris = lift[:,None]*np.array([1., amber, .45]) * tone
    limbus = step(.787, .995, radius+.017*fringe)
    iris = cornea.mix(iris, np.array([32., 24., 21.]), limbus)
    iris = cornea.mix(iris, np.array([13., 10., 10.]), step(pupil+.051, pupil-.034, radius))
    iris *= (.66 + .34*step(-.1, 3.7, top))[:,None]
    return iris, radius


def _glint(i, u, v, top):
    # One small, lid-occluded reflection reads through the material's
    # moving specular lobe. A broad, low-value shoulder softens its edge.
    dx = u + .286 + .054*np.sin(i*1.77) + .11*v
    dy = v + .137 + .028*np.cos(i*2.51) - .09*dx
    q = (dx/.131)**2 + (dy/.111)**2
    window = 172.*np.exp(-q**2.02) + 21.*np.exp(-q*.29)
    window += 54.*np.exp(-((dx-.197)**2+(dy-.076)**2)/.0026)
    return window * step(.06, 1.56, top)


def refine(i, eyes, tear, x, y):
    """Return refined sRGB samples, tear mask and total eye relief in metres."""
    colour = np.array(eyes, dtype='f')
    wet = np.array(tear, dtype='f')
    height = cornea.height(i, x, y)
    opening, _, exposure = cornea.LANDMARKS[i][2:]
    for side, (lx, ly, rx, ry) in enumerate(cornea.LANDMARKS[i][:2]):
        area = ((x > lx-2.) & (x < rx+2.) &
                (y > min(ly,ry)-17.) & (y < max(ly,ry)+17.))
        if not area.any():
            continue
        t, arch, top, bottom, u, v = cornea.contours(i, side, x[area], y[area])
        rim = np.minimum(top, bottom)
        # Do not truncate the dome abruptly at the lash line. Move the
        # transition behind the existing marginal ridge of each lid.
        radial = u*u + v*v
        previous = .00048*step(-1., 1., rim)*np.exp(-.91*radial)
        dome = .00081*np.exp(-1.02*radial)*step(-3.1, .83, rim)
        height[area] += dome - previous
        visible = (rim > 0.) & (t > .015) & (t < .985)
        if not visible.any():
            continue
        ids = np.flatnonzero(area)[visible]
        top, bottom, rim, u, v, t, arch = (
            arr[visible] for arr in (top, bottom, rim, u, v, t, arch))
        # Trim the oversoft outer edge while keeping the measured gaze.
        scale = .975 if i not in (3, 8, 11, 24) else .952
        u, v = u/scale, v/scale
        iris, radius = _iris(i, side, u, v, top)
        shade = .465 + .535*step(0., .572*opening, top)
        white = (72. + 96.*arch**1.47)*shade*(.66+.34*exposure/105.)
        sclera = white[:,None]*np.array([1., .908, .849])
        sclera = cornea.mix(sclera, colour[ids], step(.721, .918, t))
        globe = cornea.mix(sclera, iris, step(1.063, .970, radius))
        globe += _glint(i, u, v, top)[:,None]*np.array([1., 1.017, 1.045])
        # Blend back to the resident's painted corners and lash roots.
        influence = step(.075, 1.03, top)*step(.025, .65, bottom)*step(1.86, 1.25, radius)
        colour[ids] = cornea.mix(colour[ids], globe, influence)
        # Limit broad white reflections over the pupil while retaining
        # a continuous response around the limbus.
        film = step(.12, 1.74, rim) * step(1.79, .97, radius)
        film *= .52 + .22*step(.24, .78, radius)
        wet[ids] += influence*(film-wet[ids])
    return np.clip(colour, 0., 255.), wet, height
