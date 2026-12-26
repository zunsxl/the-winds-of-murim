"""Surface-following fibres on the pilot, grower and florist's tied hair."""
import random

import numpy as np


# Nose-relative section centres in thousandths of standing height.
# Drop, transverse offset, depth, approximate local radius. The cap,
# knots and ties are upstream of the first exposed sections.
_SECTIONS = {
    2: ((5, 13, 140, 12), (14, 15, 145, 17), (33, 19, 151, 22),
        (49, 20, 159, 21), (67, 23, 167, 17), (80, 24, 171, 14),
        (87, 22, 176, 13), (95, 20, 179, 11), (102, 21, 179, 10)),
    17: ((23, -43, 137, 13), (33, -41, 139, 16), (43, -39, 140, 18),
         (54, -37, 139, 16), (65, -35, 138, 12), (75, -33, 139, 6)),
    21: ((10, -37, 106, 16), (20, -38, 104, 16), (30, -40, 100, 15),
         (40, -43, 94, 16), (48, -48, 89, 15), (57, -55, 81, 11)),
}

# Each band sweeps an arc on the local section, measured from +X toward
# the back. The florist's braid has distinct turns on either side of the
# crossover. Stop each set of strands at the crease between lobes.
# Count, start/end drop, start/end azimuth range, bow, width and dye.
_BANDS = {
    2: ((11, 8, 87, (-34, 65), (-16, 84), -9, 6.6, '373431'),
        (12, 10, 96, (70, 169), (84, 163), 10, 6.2, '34312F'),
        (7, 18, 59, (108, 175), (129, 173), 6, 6.5, '3A3532'),
        (10, 50, 101, (45, 163), (65, 159), -3, 4.9, '332F2C'),
        (4, 30, 71, (-55, -17), (-33, 1), -5, 5.8, '2E2B2B')),
    17: ((9, 24, 70, (-7, 105), (14, 77), 8, 5.8, '283331'),
         (8, 26, 73, (110, 191), (82, 171), 7, 5.6, '303B38'),
         (5, 44, 75, (65, 142), (85, 137), -8, 4.1, '313B39')),
    21: ((5, 13, 31, (123, 182), (155, 213), 9, 4.6, '302622'),
         (6, 19, 42, (27, 88), (48, 116), -9, 5.0, '2E2220'),
         (7, 31, 54, (115, 190), (84, 153), -8, 5.1, '382C29'),
         (5, 37, 57, (174, 225), (141, 192), -7, 4.9, '2B2320')),
}


def _card(g, section, drop, angles, width, loft, dye, fine):
    t = np.linspace(0., 1., len(drop))
    arch = np.sin(np.pi*t)
    x, y, radius = (np.interp(drop, section[0], row) for row in section[1:])
    span = .5 * width * (.46 + .57*arch - .25*t)
    rails = np.array([-1., 0., 1.])
    az = np.radians(angles)[:, None] + rails*(span/radius)[:, None]
    radial = np.stack((np.cos(az), np.sin(az), np.zeros_like(az)), axis=-1)
    centre = np.column_stack((x, y, -drop))
    depths = np.zeros_like(az)
    # Cast outwards from inside the lock. An inward ray from the outside
    # can hit the underside of a hat or the rain cape first.
    for j, row in enumerate(radial):
        start = tuple(g.origin + g.unit*centre[j])
        for k, ray in enumerate(row):
            _, normal, _, distance = g.tree.ray_cast(start, tuple(ray), 1.7*radius[j]*g.unit)
            if distance is None or np.dot(normal, ray) < .13:
                return
            depths[j, k] = distance/g.unit
    if (np.any(depths < .35*radius[:, None]) or
            np.max(abs(np.diff(depths, axis=1))) > 3.8 or
            np.max(abs(np.diff(depths, axis=0))) > 6.):
        return
    # Both ends enter the solid hair. The middle rail rises slightly
    # above the edges to keep the card rounded in grazing light.
    depths[1:-1] += .12 * (depths[2:] + depths[:-2] - 2.*depths[1:-1])
    depths += loft*arch[:, None]*(1. - .32*abs(rails)) - .06
    points = centre[:, None, :] + radial*depths[:, :, None]
    g.ribbon(g.origin + g.unit*points, dye, 0 if fine else 1)


def add(groom):
    if groom.i not in _BANDS:
        return
    section = np.asarray(_SECTIONS[groom.i]).T
    rng = random.Random(6123 + groom.i)
    start_vertex = len(groom.verts)
    state = groom.rng.getstate()
    try:
        for count, a, b, root, end, bow, width, dye in _BANDS[groom.i]:
            for j in range(count):
                u = (j + rng.uniform(.18, .82))/count
                first = root[0] + u*(root[1]-root[0])
                last = end[0] + u*(end[1]-end[0])
                bend = bow + rng.uniform(-4., 4.)
                begin = a + rng.uniform(0., 2.5)
                finish = b - (b-a)*rng.uniform(.01, .13)
                for fine in range(1 + (j % 3 == 1)):
                    stop = finish - fine*(finish-begin)*.23
                    t = np.linspace(0., 1., max(8, round((stop-begin)/3.6)+1))
                    drift = fine*rng.choice((-1., 1.))*(5. + 8.*t)
                    angles = first + (last-first)*t + bend*np.sin(np.pi*t) + drift
                    _card(groom, section, begin+(stop-begin)*t, angles,
                          width*(.49 if fine else 1.), rng.uniform(.77, 1.15), dye, fine)
    finally:
        groom.rng.setstate(state)
    groom.follow.update(range(start_vertex, len(groom.verts)))
