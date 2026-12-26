"""Individual eyelid and gaze corrections, painted into the sculpt's own UVs.

Each pair of landmarks was picked on a 0.11-height frontal patch of the
corresponding resident. X and Y are in the patch's 256-unit coordinates.
No shared head, face texture or eye geometry is substituted.
"""
import numpy as np

from figure import step


# Left and right lid corners in projection, aperture height, gaze, lid value.
LANDMARKS = {
    1: ((59, 71, 106, 75), (154, 75, 198, 72), 9.6, .5, 101),
    2: ((68, 74, 110, 80), (159, 78, 198, 74), 10., -.3, 107),
    3: ((70, 72, 113, 83), (146, 85, 194, 76), 9.35, 1., 105),
    4: ((60, 70, 100, 79), (152, 80, 195, 73), 10.9, -.3, 97),
    5: ((60, 77, 105, 77), (155, 77, 197, 76), 9.4, 1.6, 111),
    6: ((59, 70, 103, 71), (154, 71, 192, 68), 8.1, .3, 86),
    7: ((51, 75, 94, 84), (155, 84, 197, 74), 13., -.5, 107),
    8: ((53, 68, 94, 68), (151, 68, 200, 68), 10.1, .36, 97),
    9: ((55, 78, 92, 80), (141, 80, 181, 77), 8., -.3, 84),
    10: ((62, 77, 102, 83), (152, 84, 195, 76), 12.9, .4, 112),
    11: ((66, 74, 108, 78), (151, 79, 182, 77), 9.5, -.4, 98),
    12: ((57, 86, 105, 88), (153, 89, 199, 84), 9.8, 1., 105),
    13: ((61, 85, 100, 88), (148, 89, 189, 86), 11.4, .1, 116),
    14: ((52, 69, 90, 74), (145, 75, 185, 68), 12.2, .2, 103),
    15: ((64, 82, 108, 85), (152, 84, 192, 81), 9.8, .5, 102),
    16: ((65, 62, 109, 69), (152, 69, 192, 65), 8.4, .9, 87),
    17: ((61, 81, 109, 80), (159, 79, 200, 75), 10.1, 1.4, 110),
    18: ((59, 74, 101, 81), (151, 77, 191, 69), 9.7, -.2, 98),
    19: ((55, 68, 101, 71), (156, 70, 199, 72), 8.1, .6, 93),
    20: ((65, 77, 107, 80), (158, 79, 201, 75), 9.2, -.7, 98),
    21: ((51, 66, 93, 72), (149, 74, 194, 66), 12.4, .15, 111),
    22: ((64, 82, 101, 85), (150, 84, 188, 83), 8.7, .1, 94),
    23: ((57, 83, 98, 87), (152, 87, 197, 82), 7.9, -.7, 94),
    24: ((59, 68, 93, 69), (145, 70, 191, 68), 9.25, 1., 103),
}


def mix(a, b, w):
    return a + (b - a) * w[:, None]


# Vertical asymmetry, fold height, iris radius in patch units. The iris size
# belongs to the person, independent of foreshortening or how open each lid is.
LIDS = {
    1: (-.4, 4.2, 9.0), 2: (.3, 3.9, 8.4), 3: (-.6, 2.6, 8.8),
    4: (.5, 4.6, 8.7), 5: (-.4, 3.8, 8.9), 6: (.6, 2.9, 8.3),
    7: (.5, 5.1, 9.2), 8: (-.6, 3.3, 8.8), 9: (-.3, 3.6, 8.0),
    10: (.3, 4.1, 8.9), 11: (-.5, 3.6, 8.1), 12: (-.6, 3.0, 9.0),
    13: (.4, 4.5, 8.6), 14: (.6, 5.6, 8.1), 15: (-.3, 3.6, 8.8),
    16: (.3, 2.7, 8.5), 17: (-.4, 4.6, 9.1), 18: (.4, 3.9, 8.5),
    19: (.5, 3.1, 8.8), 20: (-.6, 3.4, 8.7), 21: (.4, 4.4, 9.0),
    22: (-.3, 3.3, 8.2), 23: (.5, 3.6, 8.4), 24: (-.4, 2.9, 8.1),
}


def contours(i, side, x, y):
    """Use a common surface for albedo, normals and the corneal mask."""
    lx, ly, rx, ry = LANDMARKS[i][side]
    opening, gaze, _ = LANDMARKS[i][2:]
    delta, fold, iris = LIDS[i]
    sign = -1 if side else 1
    opening = opening * .94 + sign * delta
    # Ease the dramatic brow pitch on scowling faces without flattening
    # the gaze or transplanting another person's expression.
    slope = .61 if i in (3, 4, 7, 16, 21) else .87
    # t increases from temple to nose. The upper apex sits slightly
    # nasally, the lower lid flattens and rises towards the tear duct.
    t = .5 + sign * (x - (lx + rx) * .5) / ((rx - lx) * .932)
    v = np.clip(t, 0., 1.)
    arch = 4. * v * (1. - v)
    axis = (ly + ry) * .5 + sign * (ry - ly) * slope * (v - .5)
    upper = axis - opening * (.58 + .38 * (v - .5)) * arch ** (.62 + .052 * fold)
    lower = axis + opening * (.37 - .49 * (v - .5)) * arch ** (.58 + .07 * fold)
    lower += .67 * np.exp(-((v - .91) / .065) ** 2)
    cx = (lx + rx) * .5 + gaze + sign * .95
    cy = (ly + ry) * .5 - opening * .133
    if i == 18:
        # Compensate for the higher, foreshortened socket on image right.
        cx += 2.15 if side else -.35
        cy += .85 if side else -.35
    return t, arch, y - upper, lower - y, (x - cx) / (iris * 1.055), (y - cy) / (iris * 1.055)


def height(i, x, y):
    """Extra surface relief, in metres towards the viewer, for tangent baking."""
    relief = np.zeros_like(x, dtype='f')
    fold = LIDS[i][1]
    for side in range(2):
        t, arch, top, bottom, u, v = contours(i, side, x, y)
        inside = step(-1., 1., np.minimum(top, bottom))
        # Rounded lens and a narrow raised edge in front of the globe.
        relief += .00048 * inside * np.exp(-.91 * (u * u + v * v))
        relief += arch * (.00039 * np.exp(-((top + 1.6) / 1.86) ** 2)
                          - .00019 * np.exp(-((top + fold + .9) / 1.37) ** 2)
                          + .00025 * np.exp(-((bottom + 1.3) / 1.62) ** 2))
    return relief


def lid_skin(reference, x, y):
    """Filter across nearby skin to keep the old lashes out of the new lids."""
    a = np.clip(x, 4., 250.)
    b = np.clip(y, 0., 254.)
    col, row = a.astype('i'), b.astype('i')
    result = np.zeros((len(x), 3), dtype='f')
    for shift, weight in ((-4, .17), (-2, .20), (0, .26), (2, .20), (4, .17)):
        c = col + shift
        left = mix(reference[row, c].astype('f'), reference[row+1, c], b - row)
        right = mix(reference[row, c+1].astype('f'), reference[row+1, c+1], b - row)
        result += weight * mix(left, right, a - col)
    return result


def paint(i, source, x, y, reference):
    """Reconcile the two irises, lash roots, inner corner and lower waterline."""
    a, b, opening, gaze, value = LANDMARKS[i]
    fold = LIDS[i][1]
    colour = np.array(source, dtype=np.float32)
    wet = np.zeros(len(x), dtype='f')
    for side, (lx, ly, rx, ry) in enumerate((a, b)):
        # Keep the dense chart and sparse atlas paths independent of batch size.
        pad = 13 if i in (4, 7, 10, 12, 14, 16, 18, 19, 21) else 9
        corner = 21 if i in (11, 12, 19, 21) else pad
        area = ((x > lx - corner) & (x < rx + corner) &
                (y > min(ly, ry) - 24.) & (y < max(ly, ry) + 22.))
        if not area.any():
            continue
        X, Y = x[area], y[area]
        t, arch, top, bottom, u, v = contours(i, side, X, Y)
        rim = np.minimum(top, bottom)
        end = np.minimum(t, 1. - t) * (rx - lx)
        aperture = step(-.82, .86, rim) * step(-.6, 1.6, end)

        # Restore lid skin in a soft band, including the mismatched corners
        # of the original bake. Use both sides of the fold at the canthi.
        above = lid_skin(reference, X, Y - top - pad * .78)
        below = lid_skin(reference, X, Y + bottom + pad * .81)
        skin = mix(above, below, step(-4., 4., top - bottom))
        band = step(-pad, -1., rim) * step(-corner, .9, end)
        shade = .76 + .23 * step(-.5, -pad, rim)
        local = mix(colour[area], skin * shade[:, None], band * .93)

        # Warm corners and an upper-lid shadow fall across the globe.

        light = .41 + .59 * step(-.2, opening * .61, top)
        if i in (3, 24):
            # Both brows cast a deep shadow across the upper iris.
            light += .24 * (1. - light)
        globe = value * (.51 + .91 * arch ** 1.56) * light
        sclera = globe[:, None] * np.array((1., .90, .83))
        duct = step(.73, .949, t)
        sclera = mix(sclera, skin * np.array((.72, .61, .60)), duct)
        radius = np.hypot(u, v)
        angle = np.arctan2(v, u)
        strands = np.sin(angle * 29 + radius * 3.1 + i) + .6 * np.sin(angle * 53 - radius * 5.)
        pigment = (26. + 30. * step(-.39, .70, v) + 4.3 * strands) * value / 101.
        iris = pigment[:, None] * np.array((1.12, .775, .54))
        iris = mix(iris, np.array((23., 17., 14.)), step(.74, .99, radius))
        iris = mix(iris, np.array((12., 10., 9.)), step(.54, .34, radius))
        eye = mix(sclera, iris, step(1.24, .86, radius))
        # A single soft, lid-clipped window reflection. Both eyes share
        # the light direction. Small changes in tilt and aperture alter
        # the apparent size and position across the cast.
        offset = .29 + .067 * np.sin(i * 1.77)
        dx = u + offset + .045 * v
        dy = v + .155 + .042 * np.cos(i * 2.51)
        glint = np.exp(-((dx / .14) ** 2 + (dy / .119) ** 2))
        glint *= step(.06, 1.55, top) * (.86 + .14 * np.cos(i))
        eye += glint[:, None] * np.array((124., 127., 128.))
        local = mix(local, eye, aperture)

        # Taper the lash roots, leaving the nasal corner and lower lid open.
        lash = np.exp(-((top + .20) / (1.54 + .5 * arch - .62 * t)) ** 2)
        lash *= step(-4., 3., end) * (1. - .73 * step(.60, 1., t))
        if i in (3, 24):
            lash *= .84
        local = mix(local, np.array((23., 14., 11.)), lash * .86)
        crease = np.exp(-((top + 1. + fold * arch) / 1.31) ** 2)
        local *= (1. - .18 * crease * arch)[:, None]
        water = np.exp(-((bottom + .97) / .89) ** 2) * arch
        local *= (1. - .22 * arch * np.exp(-((bottom + .08) / .82) ** 2))[:, None]
        local = mix(local, skin * np.array((1.05, .94, .91)), water * .73)
        # Cast soft, interrupted shadows at the outer lash roots.
        fringe = step(.74, .08, t) * step(-4., 5., end)
        knots = np.sin(2.21 * X + top + i) + np.sin(3.16 * X + top * .64)
        local *= (1. - fringe * (.19 + .062 * knots) * np.exp(-((top + 1.) / 2.29) ** 2))[:, None]
        # Carry the fold around the rim, leaving a narrow margin of skin.
        trough = np.exp(-((bottom + 3.6) / 1.45) ** 2)
        local *= (1. - arch * trough * (.05 + .075 * step(.7, .25, t)))[:, None]
        colour[area] = local
        # Only expose the tear film away from the lashes. Soften specular
        # response over the sclera and keep the pupil dark in sky lighting.
        film = step(.12, 1.83, rim) * step(1.78, .72, radius)
        wet[area] = film * (.60 + .19 * step(.24, .82, radius))
    return np.clip(colour, 0., 255.), wet


def refine(f, edges):
    """Give the existing lids a small amount of relief without changing the UVs."""
    v = np.array(f.v, dtype='f')
    a, b, opening, gaze, value = LANDMARKS[f.p.i]
    near = v - f.nose
    mask = ((np.abs(near[:, 0]) < .058) & (near[:, 1] < .04) &
            (near[:, 2] > -.006) & (near[:, 2] < .055))
    u, h = (near[mask][:, [0, 2]] * [256. / .11, -256. / .11] + 128.).T
    depth = near[mask, 1] * (256. / .11)
    relief = np.zeros_like(depth)
    support = np.zeros_like(depth, dtype=bool)
    for side, (x0, y0, x1, y1) in enumerate((a, b)):
        _, arch, top, bottom, _, _ = contours(f.p.i, side, u, h)
        dx = u - (x0 + x1) * .5 - gaze
        dy = h - (y0 + y1) * .5 + opening * .133
        # Resurface only the exposed globe and the close-fitting lids.
        # A broad cap suppresses dents in the source without moving the
        # corners, the brows or the cheek. Fine relief is in the normals.
        centre = (abs(dx) < 10.) & (abs(dy) < 7.)
        if not np.any(centre):
            continue
        anchor = np.median(depth[centre])
        cap = anchor - 3.4 + (dx * dx + dy * dy) / 50.
        fit = step(-9., .55, np.minimum(top, bottom)) * step(.02, .24, arch)
        fit *= step(17., 9., abs(depth - anchor))
        relief += fit * np.clip(cap - depth, -5., 5.)
        support |= (abs(dx) < 32.) & (abs(dy) < 22.) & (abs(depth - anchor) < 24.)
    # Interpolate displacements in 3D. Some source lids fold almost
    # edge-on, so a direct frontal displacement could invert thin facets.
    points = np.stack((u[support], depth[support], h[support]), axis=1)
    delta = points[:, None, :] - points
    weights = np.exp(-np.sum(delta * delta, axis=2) / 41.)
    relief[support] = np.sum(weights * relief[support], axis=1) / (1. + weights.sum(axis=1))
    v[mask, 1] += relief * (.11 / 256.)
    if f.p.i == 3:
        # The shipwright's last narrow lock nearly touches his open collar.
        # Trim it back and spread the lower wisp without disturbing the lapel.
        strand = f.beard(v, edges)
        taper = step(.049, .108, -near[strand, 2])
        v[strand, 2] += .0197 * taper
        v[strand, 1] -= .0061 * taper
        v[strand, 0] += (near[strand, 0] * .939 + .00122) * taper
    return v
