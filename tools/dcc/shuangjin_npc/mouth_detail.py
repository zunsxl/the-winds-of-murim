"""Close-up detail for the measured lip shapes in mouth.py.

All distances are in nose-centred portrait coordinates until the final
microrelief conversion. Preserve the underlying colour, expression and
sculpt. The crease and both rolls share a profile across all three maps.
"""
import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates

from complexion import WEAR
from figure import step
from mouth import LIPS, contact
from whiskers import MOUSTACHE


# Visible upper border measured above the contact at eighths of each
# mouth. The two peaks sit on either side of the philtrum. No inferred
# upper border where a moustache covers it.
BORDER = {
    1: (3.5, 4., 5., 4., 4.7, 3.8, 2.8),
    2: (3., 4.6, 5.4, 5., 6., 5., 3.3),
    3: (2.8, 3.6, 4.7, 3.8, 4., 4.3, 3.1),
    4: (3.1, 5., 6.9, 5.9, 7.3, 5.9, 3.7),
    5: (3.6, 4.6, 5.8, 5.4, 6.2, 5., 3.5),
    7: (3., 5.4, 7.7, 6.5, 8., 6.1, 3.9),
    10: (3.1, 5.2, 7.6, 6.8, 8.7, 6., 3.9),
    11: (3.2, 4.2, 5.8, 5.3, 5.5, 4.8, 2.8),
    12: (3.2, 5.2, 6.1, 6., 5.9, 4.6, 2.8),
    13: (2.9, 4.8, 6.8, 5.8, 6.6, 4.2, 2.6),
    15: (4., 4.8, 5.4, 5.2, 6.1, 5.7, 3.9),
    16: (2.8, 4., 4.7, 4.1, 4.8, 4., 2.7),
    17: (3.1, 4., 4.8, 4.3, 4.9, 3.8, 2.6),
    18: (3.8, 4.7, 6.1, 5.4, 7.3, 5.1, 3.3),
    20: (3.2, 4.4, 5.7, 5.1, 7., 5.2, 3.7),
    21: (3.1, 4.7, 5.6, 4.8, 5.1, 4.3, 2.7),
    23: (3.7, 4.3, 6.1, 5.3, 5.6, 5.1, 3.8),
}


def _folds(i, x, distance, side):
    """Fine furrows follow the lip as it fans out from the centre.

    Sample the same fields at any bake density. Warp the coordinates
    before sampling to let folds diverge, branch and fade along the lip.
    """
    rng = np.random.default_rng(71339 + 181 * i)

    def field(u, v):
        return map_coordinates(rng.standard_normal((24, 160), dtype='f'),
                               (v, u), order=3, mode='reflect')

    bend = field(x * .16, distance * .18 + 10.)
    arc = x + .52 * bend - side * abs(distance) * .23
    wide = field(arc * .39, distance * .21 + 10.)
    fine = field(arc * .96, distance * .38 + 10.)
    furrows = step(.35, 1.95, wide + .56 * fine)
    return furrows, fine


def _contact_shift(patch, distance, scale):
    """Follow the original changes in pressure between measured landmarks."""
    value = gaussian_filter(patch[..., 1], .54 * scale)
    near = np.exp(-.5 * (distance / 1.38)**2)
    shade = np.exp(-value / 12.) * near
    shift = (shade * distance).sum(0) / np.maximum(1.e-12, shade.sum(0))
    return gaussian_filter1d(np.clip(shift, -.69, .69), .78 * scale)


def _smile(patch, x, d, gap):
    """Restore the grower's soft enamel facets under her lip shadow."""
    opening = step(112., 119., x) * step(169., 161., x)
    teeth = step(.12, 1.82, d) * step(-.3, 1.47, gap-d) * opening
    end = np.exp(-((d - gap) / .84)**2) * opening
    shade = np.zeros_like(x)
    for centre, tilt in ((118., -.15), (125., -.09), (135.5, .07),
                         (146.7, .14), (156.3, .16), (163., .19)):
        across = x - centre - tilt * (d-3.5)
        shade += np.exp(-(across / .76)**2) + .56 * np.exp(-(across / 1.72)**2)
    patch += (teeth * (3.4 - 8.1*shade) - 16.*end)[..., None]


def refine(i, rgb, height, rough):
    """Update the full portrait arrays in place before the whisker pass."""
    left, right, levels, top, bottom, strength = LIPS[i]
    age, _ = WEAR[i - 1]
    scale = len(rgb) / 256.
    bounds = np.s_[int((min(levels)-20)*scale):int((max(levels)+27)*scale),
                   int((left-9)*scale):int((right+9)*scale)]
    patch = rgb[bounds]
    y, x = np.indices(patch.shape[:2], dtype='f')
    x = (x + bounds[1].start + .5) / scale
    y = (y + bounds[0].start + .5) / scale
    t = (x - left) / (right - left)
    side = 2. * t - 1.
    radius = abs(side)
    line = contact(levels, t[0])[None, :]
    d = y - line
    visible = step(1.04, .88, radius)
    if i in MOUSTACHE:
        # Restrict the effect to the visible slot beneath the moustache.
        visible *= step(.94, .71, radius) * step(-1.5, 1., d)
    else:
        d -= .82 * _contact_shift(patch, d, scale)
    gap = 0.
    if i == 17:
        # The upper edge curves up to image right. The lower edge sits
        # a little farther down than the broad form in the colour pass.
        gap = 7.2 * step(.67, .32, abs(2 * t - 1.18))
        _smile(patch, x, d, gap)

    # Let the upper border rise on each side of the philtrum and let
    # the fuller lower lip end well inside the corners.
    taper = step(1.02, .21, radius)
    bow = np.exp(-((radius - .27) / .23)**2)
    if i in BORDER:
        upper = contact((.8, *BORDER[i], .8), t[0])[None, :]
    else:
        upper = top * taper
    # The lower edge follows the sweep of the expression without echoing
    # each of the two smaller indentations in the upper lip.
    sweep = gaussian_filter1d(line, 6.8*scale, axis=1)
    lower = bottom * (.14 + .86*taper) + (sweep - line) * taper
    up = step(-upper-1., -upper+1., d) * step(.3, -1.5, d)
    low = step(lower+1.4, lower-1.1, d-gap) * step(-.3, 1.4, d-gap)
    lip = (up + low) * visible
    furrows, fine = _folds(i, x, d - gap * .5, side)

    # Vary the width and pressure of the contact. The upper lip overlaps
    # the lower most just beside the centre, opening towards the corners.
    pressure = .45 + .31 * bow + .39 * taper
    width = .58 + .36 * bow + .09 * taper
    crease = np.exp(-(d / width)**2) * visible
    upper_roll = np.exp(-((d + upper*.45) / (.86 + upper*.39))**2)
    lower_roll = np.exp(-((d - gap - lower*.45) / (.93 + lower*.43))**2)
    ridge = np.exp(-((d + upper + .54) / 1.04)**2) * visible * taper
    columns = visible * bow * np.exp(-((d + upper + 3.) / 4.1)**2)
    if i in MOUSTACHE:
        ridge *= 0.
        columns *= 0.
        upper_roll *= 0.

    # Compress old soft shadows into the actual contact region. Keep the
    # response local to the lip rather than drawing an outline in skin.
    smoothed = gaussian_filter(patch, (.32*scale, .48*scale, 0.))
    patch += (smoothed - patch) * (.74 * np.maximum(lip, crease))[..., None]
    if i == 21:
        # Ease a triangular shadow at the florist's right corner. Retain
        # the small beauty mark beneath the other side of the mouth.
        corner = np.exp(-((x-157.)/4.8)**2 - ((y-159.)/3.5)**2)
        patch += (gaussian_filter(patch, (2.*scale, 2.*scale, 0.)) - patch) * corner[..., None]
    if i == 18:
        # The weaver's baked key light washes out one half of her lower lip.
        glare = step(84., 168., patch[..., 1]) * visible
        glare *= step(-2., 3., d) * step(19., 8., d)
        patch -= glare[..., None] * [10., 18., 16.]
    occlusion = crease * pressure * (.22 + .34*strength)
    occlusion *= 1. - .18 * furrows
    patch -= np.maximum(0., patch - [29., 12., 10.]) * occlusion[..., None]
    # The skin immediately above the border has a faint, warm return.
    # Distinguish the upper plane and turn the lower one under at its base.
    definition = 1. - .37 * age
    patch += (definition * (10.3*ridge + 2.7*columns))[..., None]
    patch -= (definition * up * visible)[..., None] * [5., 10., 6.]
    turn = step(.45, .91, (d-gap)/lower) * step(lower+2.6, lower-2.2, d-gap)
    patch -= (turn * visible * taper)[..., None] * [5., 9., 6.]
    pigment = step(20., 69., patch[..., 1])
    patch += (lip * pigment * (1.5*fine - (8.2 + 3.*age)*furrows))[..., None]
    patch += (low * visible * taper)[..., None] * [2.8, -.7, 1.5]
    np.clip(patch, 0., 255., out=patch)

    # Retain a very shallow channel at contact and soft, broken highlights
    # on the upward-facing roll. Heights below are measured in micrometres.
    channel = pressure * np.exp(-(d / 1.21)**2)
    volume = taper * (239.*upper_roll + 277.*lower_roll) - 222.*channel
    detail = 9.*fine - (54. + 26.*age)*furrows
    height[bounds] += (visible*volume + 88.*ridge + 128.*columns + lip*detail)*1.e-6
    rough[bounds] += lip*(.04*furrows - .048) - .055*low*visible*taper
