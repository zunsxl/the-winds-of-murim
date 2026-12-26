"""Local mouth detail in the nose-centred projection used by finish.face_sample."""
import numpy as np

from figure import step


# Corner abscissae, seven heights along the lip contact (upper edge of
# teeth for 17), exposed upper and lower lip depth, contact strength.
# The moustaches on 8, 9, 14, 19 and 22 obscure most of the upper lip.
LIPS = {
    1: (84, 175, (175, 174.6, 174, 175.8, 173.9, 174.4, 175), 6, 11, .35),
    2: (101, 168, (158, 163, 164, 165.2, 162.7, 161, 155), 6, 10, .46),
    3: (91, 174, (170, 168.4, 168.6, 170.5, 170.3, 170.9, 173), 5, 8, .34),
    4: (89, 151, (160, 159, 158.2, 160.2, 158.9, 160, 162), 8, 12, .48),
    5: (92, 166, (158, 160.5, 160, 161.7, 159.8, 160.1, 157), 6, 9, .46),
    6: (91, 158, (165, 169, 170, 171.6, 169.8, 169, 165), 5, 7, .31),
    7: (95, 158, (173, 172, 170, 171.9, 170.4, 171.8, 169), 9, 13, .47),
    8: (79, 174, (174, 172.3, 172, 173.5, 171, 170.8, 172), 2, 12, .34),
    9: (84, 145, (166, 164, 163.7, 164.6, 163.6, 164.3, 166), 2, 7, .34),
    10: (96, 153, (162, 163, 162.6, 164.4, 162.7, 163.4, 163), 8, 11, .43),
    11: (95, 161, (160, 158.6, 156.4, 157.9, 156.3, 157.8, 159), 6, 9, .51),
    12: (89, 167, (168, 173, 172.5, 175.3, 173.6, 173.8, 169), 8, 13, .52),
    13: (88, 162, (157, 161.1, 161.4, 163.3, 161, 161.2, 157), 7, 13, .39),
    14: (80, 159, (172, 171.8, 170.1, 170.4, 169.5, 170, 171), 2, 7, .32),
    15: (92, 160, (174, 173, 172.1, 174.2, 172.7, 173.9, 172), 6, 11, .44),
    16: (95, 162, (158, 158.4, 157.1, 158.1, 156, 156.2, 157), 6, 10, .39),
    17: (79, 182, (169, 172.4, 171.6, 170.1, 167.3, 167.6, 162), 5, 11, .36),
    18: (89, 159, (174, 172.8, 169, 170.5, 169, 171, 172), 6, 10, .48),
    19: (89, 153, (176, 174, 173.8, 174.6, 173.4, 173.5, 174), 2, 6, .3),
    20: (94, 164, (172, 171.5, 170, 172.1, 170, 171, 174), 7, 11, .42),
    21: (91, 159, (157, 159, 157.7, 159.5, 157.5, 158.3, 155), 6, 10, .49),
    22: (98, 154, (176, 173.8, 172.5, 173.5, 172.2, 173.4, 175), 2, 9, .35),
    23: (84, 159, (177, 173.5, 170.6, 171.6, 170.5, 173.6, 175), 7, 10, .45),
    24: (85, 159, (166, 162, 158.5, 160.6, 159.3, 163, 166), 5, 9, .4),
}


def contact(heights, t):
    """Interpolate through every landmark with continuous tangents."""
    s = np.clip(t * 6., 0., 6.)
    j = np.minimum(s.astype(int), 5)
    u = s - j
    h = np.array(heights)
    m = np.gradient(h)
    return (h[j] + (h[j + 1] - h[j]) * u * u * (3 - 2 * u)
            + u * (1 - u) * ((1 - u) * m[j] - u * m[j + 1]))


def normal_weight(i, x, y):
    """Retain source normals outside the constable's split muzzle islands."""
    if i != 11:
        return 1.
    # The original tangent map has discontinuities across both lip rolls.
    # Keep the sculpted volume and the separately baked skin relief here.
    across = step(55., 36., abs(x - 128.))
    along = step(131., 144., y) * step(189., 174., y)
    return (1. - across * along)[:, None]


def paint(i, source, x, y, reference):
    """Refine existing vermilion and occlusion without replacing local colour."""
    colour = np.array(source, dtype='f', copy=True)
    left, right, heights, top, bottom, strength = LIPS[i]
    near = ((x > left - 13) & (x < right + 6) &
            (y > min(heights) - 16) & (y < max(heights) + 26))
    t = (x[near] - left) / (right - left)
    centre = contact(heights, t)
    d = y[near] - centre
    side = abs(2 * t - 1)
    fade = step(1.09, .89, side)
    fullness = np.sqrt(np.maximum(0., 1 - side * side))
    opening = 0.
    rgb = colour[near].astype(float)
    if i == 17:
        # Keep the exposed teeth in her smile. Reduce baked glare and
        # let the corners fall away into shadow.
        opening = 6.3 * step(.79, .17, abs(2 * t - 1.14))
        enamel = step(-.4, 1.7, d) * step(opening + 1, opening - 1, d)
        enamel *= step(.27, .43, t)
        rgb += enamel[:, None] * (np.array([182., 144., 118.]) - rgb) * .39
    # Broaden the sampled tones on both sides of the old, blocky seam.
    # This leaves pigment and the light across each face intact.
    col = np.clip(np.rint(x[near]).astype(int), 0, 255)
    up = np.rint(centre - 4).astype(int)
    lo = np.rint(centre + opening + 4).astype(int)
    base = (reference[up, col].astype(float) + reference[lo, col]) * .5
    soften = np.exp(-(d / 3.4) ** 2) * fade
    rgb += (base - rgb) * (.34 * soften[:, None])
    # Two upper lobes, a fuller lower lip and a small return at the corners.
    bow = np.exp(-((side - .31) / .23) ** 2)
    upper = np.exp(-((d + top * .46) / (top * (.49 + .2 * bow))) ** 2)
    lower = np.exp(-((d - opening - bottom * .48) / (bottom * .48)) ** 2)
    if top > 2:
        rgb += (upper * fullness)[:, None] * [1., -5., -2.]
    rgb += (lower * fullness)[:, None] * [6., .5, 2.5]
    rim = np.exp(-((d - opening - bottom * .43) / 1.86) ** 2)
    rgb += (rim * step(.66, .12, side))[:, None] * [5., 4., 3.]
    seam = np.exp(-(d / (1.05 + .58 * bow + .36 * side)) ** 2)
    fold = np.exp(-((side - .945) / .082) ** 2 - (d / 2.6) ** 2)
    shadow = strength * fade * seam * (.61 + .39 * fullness) + .091 * fold
    # Limit the difference at sunlit corners, especially on pale skin.
    target = np.maximum([35., 12., 10.], base * [.49, .29, .31])
    rgb += (target - rgb) * shadow[:, None]
    if i == 13:
        # Soften the dark fleck that extends beyond her left corner.
        fleck = np.exp(-((x[near] - 89) / 6.3) ** 2 - ((y[near] - 157) / 4.5) ** 2)
        rgb += (reference[159, 103] - rgb) * (.74 * fleck[:, None])
    colour[near] = np.clip(rgb, 0., 255.)
    return colour
