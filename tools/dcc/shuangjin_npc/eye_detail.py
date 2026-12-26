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


# Depth of the iris in roster order, and the pale ring of age.
IRIS = (.90, 1.00, .94, .84, .98, .88, 1.02, .92, .97, .86, .93, .87,
        1.00, .96, 1.02, .82, .95, 1.03, .90, .85, .95, .98, .89, 1.12)
ARCUS = {3: .20, 6: .08, 8: .14, 14: .32, 17: .26, 19: .36, 22: .14}
# Radius of the corneal cap in iris radii, and the slope it levels off at.
# Tighter than life, so that a wide window gathers into one small highlight
# beside the pupil instead of a pane across it.
CORNEA, STEEPEST = .60, 1.05
# Height on the iris, in its radii, where the cheek and lower lid begin to
# block what the film reflects, and where they block it all.
OPEN, BLOCKED = -.14, .03
# Lower under a wide brim, which hides the top of every light.
BRIM = {17: .15}
# The nose, brow, hair or hat hides the window from some eyes, and the coarse
# mesh tucks a few under the brow. Per eye, the lean of the lens to the right
# and up that finds the brightest light left to it, and the gain on its film.
LEAN = {
    1: ((.15, .17, 1.00), (-.09, .20, 1.00)),
    2: ((.05, .05, 1.63), (-.19, .03, 1.90)),
    3: ((.23, .64, 1.02), (-.73, 2.92, 2.20)),
    4: ((.18, .74, 1.00), (.06, 1.29, 1.57)),
    5: ((.17, .42, 1.00), (.02, .39, 1.00)),
    6: ((.17, .01, 2.20), (-.11, -.04, 2.20)),
    7: ((.15, 1.05, 1.66), (-.15, .47, 2.20)),
    8: ((.03, .60, 2.20), (.14, .03, 2.20)),
    9: ((.19, .65, 1.00), (.12, .69, 1.01)),
    10: ((.22, .48, 1.00), (-.13, .53, 1.00)),
    11: ((.19, .74, 1.00), (.10, 0., 1.17)),
    12: ((.07, .43, 1.00), (-.02, .25, 1.00)),
    16: ((-.05, .52, 1.00), (-.17, .50, 1.95)),
    19: ((.10, -.08, 1.00), (.04, .63, 1.00)),
    20: ((.08, .28, 1.00), (-.10, .11, 1.46)),
    21: ((.15, .47, 1.00), (-.08, .40, 1.00)),
    22: ((.21, .52, 1.00), (.10, .34, 1.24)),
    23: ((.45, .31, 1.00), (-.17, .35, 1.00)),
    24: ((.46, 2.86, 2.20), (-.42, 2.44, 2.20)),
}
# Open film on those eyes, an oval beside the pupil in iris radii, so that an
# open sky leaves one round highlight as well. Centre, then radii.
POOL = -.24, -.15, .38, .34
# Film at the centre of that oval. The small bright core stands out under a
# plain sky, where a wide one would only cloud the pupil.
CORE = 2.1
# Ripple of the tear film, as slope. It breaks up the straight edges that a
# window or a doorway would otherwise show in the reflection.
RIPPLE = .05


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
    tone = IRIS[i-1]*(1. + .071*np.cos(2.31*i))
    amber = .664 + .051*np.sin(.74*i)
    light = step(-.37, .62, v+.09*u)
    lift = 42. + 37.*light + pattern
    iris = lift[:,None]*np.array([1., amber, .45]) * tone
    limbus = step(.787, .995, radius+.017*fringe)
    iris = cornea.mix(iris, np.array([32., 24., 21.]), limbus)
    haze = np.exp(-((radius-.90)/.075)**2)*(.8+.2*stroma)
    iris = cornea.mix(iris, np.array([112., 108., 101.]), .62*ARCUS.get(i, 0.)*haze)
    iris = cornea.mix(iris, np.array([13., 10., 10.]), step(pupil+.051, pupil-.034, radius))
    iris *= (.66 + .34*step(-.1, 3.7, top))[:,None]
    return iris, radius


def _cap(radius):
    """Outward slope of a spherical cornea that runs out into the white."""
    r = np.minimum(radius, .97*CORNEA)
    slope = r/np.sqrt(CORNEA**2-r*r)
    return STEEPEST*np.tanh(slope/STEEPEST) * step(1.24, .90, radius)


def _ripple(i, side, u, v):
    rng = np.random.default_rng(77003 + 2*i + side)
    out = np.zeros((len(u), 2), dtype='f')
    for size in (5., 7.5, 11.):
        turn, a, b = rng.uniform(0., 2.*np.pi, 3)
        s, c = np.sin(turn), np.cos(turn)
        out[:, 0] += np.sin(size*(c*u + s*v) + a)*4./size
        out[:, 1] += np.sin(size*(c*v - s*u) + b)*4./size
    return RIPPLE*out*step(1.1, .8, np.hypot(u, v))[:, None]


def refine(i, eyes, tear, x, y):
    """Return refined sRGB samples, tear mask, lid relief in metres, the
    corneal slope towards +x and +y of the chart, the share of the film
    that reflects only the cheek, and the open film over the iris."""
    colour = np.array(eyes, dtype='f')
    wet = np.array(tear, dtype='f')
    height = cornea.height(i, x, y)
    slope = np.zeros((len(x), 2), dtype='f')
    shelter = np.zeros_like(wet)
    clear = np.zeros_like(wet)
    opening, _, exposure = cornea.LANDMARKS[i][2:]
    for side, (lx, ly, rx, ry) in enumerate(cornea.LANDMARKS[i][:2]):
        area = ((x > lx-2.) & (x < rx+2.) &
                (y > min(ly,ry)-17.) & (y < max(ly,ry)+17.))
        if not area.any():
            continue
        t, arch, top, bottom, u, v = cornea.contours(i, side, x[area], y[area])
        rim = np.minimum(top, bottom)
        # The lens itself is steeper than any height field could show next
        # to the lids. Return its slope and leave only the lid relief here.
        radial = u*u + v*v
        previous = .00048*step(-1., 1., rim)*np.exp(-.91*radial)
        height[area] -= previous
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
        # Blend back to the resident's painted corners and lash roots.
        influence = step(.075, 1.03, top)*step(.025, .65, bottom)*step(1.86, 1.25, radius)
        colour[ids] = cornea.mix(colour[ids], globe, influence)
        # A moving light needs one curved, glossy surface to travel over.
        cap = _cap(radius)/np.maximum(radius, 1.e-4)*step(-.2, .9, rim)
        slope[ids] = -np.stack((u, v), 1)*cap[:, None]
        slope[ids] += _ripple(i, side, u, v)*step(-.2, .9, rim)[:, None]
        if i in LEAN:
            right, up, gain = LEAN[i][side]
            away = np.hypot((u-POOL[0])/POOL[2], (v-POOL[1])/POOL[3])
            slope[ids] += np.outer(step(2.1, 1., away)*step(-.2, .9, rim), (-right, up))
        shelter[ids] = step(OPEN, BLOCKED, v - BRIM.get(i, 0.))*step(1.25, .95, radius)
        clear[ids] = (1.-shelter[ids])*step(.86, .52, radius)*influence*(1.-.75*step(-.04, .20, u))
        if i in BRIM:
            clear[ids] *= 1.7
        if i in LEAN:
            film = .6*gain*step(1., .25, away)
            clear[ids] = (film + (max(CORE, 1.1*gain)-film)*step(.62, .12, away))*influence
    return np.clip(colour, 0., 255.), wet, height, slope, shelter, clear
