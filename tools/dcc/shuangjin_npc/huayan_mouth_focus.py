"""Resolve Hua Yan's nose and lips on the original, upright 1024 px chart."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates


def _ease(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def _bell(distance, size):
    return np.exp(-(distance/size)**2)


def _arc(x, knots, heights):
    return PchipInterpolator(knots, heights)(np.clip(x, knots[0], knots[-1])).astype('f')


def _nose(d, rough, h, x, y):
    # The wings turn at slightly different heights. Fit a small, teardrop
    # shaped pocket to each opening and leave the columella between them.
    for side, (knots, roof, floor) in enumerate((
            ([455, 460, 466, 475, 484, 494], [489, 483, 482, 485, 491, 500],
             [489, 493, 496, 497, 498, 500]),
            ([538, 546, 557, 566, 572, 576], [504, 494, 487, 486, 488, 493],
             [504, 503, 501, 500, 497, 493]))):
        u = x - knots[0]
        s = u/(knots[-1]-knots[0])
        arch = _ease(0., .18, s)*_ease(1., .8, s)
        upper = y - _arc(x, knots, roof)
        lower = _arc(x, knots, floor) - y
        inside = _ease(-1.9, 3.6, upper)*_ease(-3.4, 4., lower)
        opening = inside * _ease(-.04, .21, s)*_ease(1.02, .79, s)
        # Derive the occluded tint from this same nostril.
        dark = np.quantile(d[opening > .8], .08, axis=0)
        d += (.54*opening)[..., None]*(dark*.83-d)
        lip = _bell(upper+3., 2.6) * arch
        rim = _bell(lower+2.4, 3.6) * arch
        h += .39*lip + .16*rim - .60*opening
        d += (11.*lip + 6.*rim)[..., None]*[1., .82, .64]
        rough += 13.*opening - 4.*lip

        # Follow a short section of each ala into the adjacent cheek.
        v = (y-474.)/32.
        offset = 100. - 12.*(v+.38)**2
        dx = (x-514.)*(1. if side else -1.) - offset
        taper = _bell(v+.05, .85)
        groove = taper*_bell(dx, 3.4)
        swell = taper*_bell(dx+6., 5.4)
        h += -.31*groove + .26*swell
        d += (6.*swell-10.*groove)[..., None]*[.8, 1., .94]
    tip = _bell((x-514.)/26., 1.)*_bell(y-451., 13.)
    rough -= 6.*tip
    d += tip[...,None]*[3., 3., 2.]
    # Two philtral columns broaden where they meet the peaks of the bow.
    v = np.clip((y-517.)/78., 0., 1.)
    distance = abs(x-515.) - 12. - 18.*v**1.3
    envelope = _ease(508., 550., y)*_ease(604., 589., y)
    ridge = envelope*(_bell(distance, 6.8)-.52*_bell(distance+10., 7.))
    d += ridge[...,None]*[4., 5., 4.5]
    h += .52*ridge


def _mouth(d, rough, h, x, y):
    # Sample the existing colour on either side of the original border.
    # Shorten the transition in the inward direction only, keeping the
    # centre of each roll and the colour of both cheeks intact.
    top = _arc(x, [356,389,416,447,474,490,517,537,561,583,609,635,674],
               [634,630,617,601,594,596,604,600,598,606,618,636,633])
    bottom = _arc(x, [356,389,413,441,469,503,540,564,591,614,642,674],
                  [634,650,670,683,692,695,696,693,683,672,651,633])
    seam = _arc(x, [347,370,410,437,466,483,511,542,562,581,627,645,665,682],
                [631,637,640,639,637,638,642,640,639,639,641,640,636,630])
    u = x - 514.
    edge = abs(u)
    v = y - seam
    pigment = _ease(136., 86., edge)
    upper = y-top
    lower = bottom-y
    shift = pigment*(.92*upper*_bell(upper, 7.7)-.79*lower*_bell(lower, 11.))
    # Tighten the lower roll's transition with respect to its curved
    # contact line. The lip corners close a little higher than the centre.
    shift += .80*v*_bell(v, 5.)*_ease(169., 119., edge)
    row, col = np.indices(x.shape, dtype='f')
    base = gaussian_filter(d, (1.25, 1.25, 0.))
    for c in range(3):
        sample = map_coordinates(base[...,c], [row+shift, col], order=1, mode='nearest')
        d[...,c] += sample-base[...,c]

    ridge = pigment*_bell(upper+2., 3.)
    hollow = pigment*_bell(upper-4., 3.1)
    fold = pigment*_bell(lower+1., 4.)
    corn = _bell(edge-146., 19.)
    closure = _bell(v, 1.82)*_ease(172., 147., edge)
    d += (7.*ridge-3.*hollow-5.*fold-11.*corn*closure)[...,None]*[1., .92, .79]
    h += .42*ridge-.22*hollow-.22*fold-.46*closure
    rough += 11.*closure - 5.*ridge

    # Irregular tapering creases interleave with small, smoother planes.
    # Give each lip a separate fan and keep its grooves inside the border.
    rng = np.random.default_rng(15273)
    for sign, margin in ((-1., upper), (1., lower)):
        s = sign*v
        weight = _ease(-1., 5., s)*_ease(1., 8., margin)*_ease(139., 103., edge)
        for centre in np.arange(-124., 125., 6.7):
            xpos = centre+rng.uniform(-2., 2.)
            line = xpos + rng.uniform(-.12, .12)*s + .0018*xpos*s
            dt = u - line - rng.uniform(-1.4,1.4)*np.sin(s*rng.uniform(.07,.15))
            start = rng.uniform(6., 31.)
            length = rng.uniform(6., 18.)
            amp = rng.uniform(.48, 1.07)
            width = rng.uniform(.76, 1.54)
            active = weight*_bell(s-start, length)*amp
            crease = active*(_bell(dt, width)-.45*_bell(dt-1.75, width*1.28))
            d -= crease[...,None]*[14., 10., 9.]
            rough += 8.*crease
            h -= .24*crease
    roll = _bell(v-19., 8.)*_bell(edge, 73.)*_ease(0., 8., lower)
    shine = roll*(.52+.48*np.cos(.084*u+.32*np.cos(.61*u)))**2
    d += shine[...,None]*[5., 6., 6.]
    rough -= 14.*shine
    h += .14*shine


def apply(maps):
    """Modify D, N and green roughness in place after huayan_facedetail.refine."""
    area = np.s_[392:749, 310:718]
    d, n, orm = (maps[k][area] for k in ('D','N','ORM'))
    y, x = np.mgrid[area].astype('f')
    h = np.zeros_like(x)
    _nose(d, orm[...,1], h, x, y)
    _mouth(d, orm[...,1], h, x, y)
    # On this quarter-turned sheet, positive U points up and positive
    # V points left. Convert the height gradients accordingly.
    gy, gx = np.gradient(gaussian_filter(h, .94))
    affected = (np.abs(gx)+np.abs(gy)) > .0001
    vec = n[affected]/127.5 - 1.
    vec[:, 0] += gy[affected]
    vec[:, 1] += gx[affected]
    vec /= np.maximum(1.e-6, np.linalg.norm(vec, axis=1, keepdims=True))
    n[affected] = (vec+1.)*127.5
