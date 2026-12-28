"""Wear and timber joints at the west entrance of D4-02. All dimensions in metres."""
from __future__ import annotations

import random

import numpy as np

from tools.shuangjin.arch.geo import plate, rz
from tools.shuangjin.arch.joinery import DARK, WORN, column, upright


def ashlar(m, centre, size, mat, yaw, bevel, color, grain=(0, 1, 0)):
    """A staggered stone with its original top face and a chipped front arris.

    The six treads, including the kerb, rise eastwards. A stone's own stream
    controls its chips. One ordinary box projection still advances the flight.
    """
    rng = random.Random("hall step %.3f %.3f" % tuple(centre[:2]))
    x, y, z = np.asarray(size) / 2
    span = y - bevel
    cuts = np.linspace(-span, span, max(5, round(span * 11)))
    chip = rng.uniform(-.78, .78) * span
    gap = min(rng.uniform(.044, .11), span * .2)
    depth = rng.uniform(.010, .033) if rng.random() < .62 else 0
    shoulder = rng.uniform(.29, .63) * gap
    if depth:
        cuts = sorted([u for u in cuts if abs(u - chip) > gap + .012] +
                      [chip - gap, chip - shoulder, chip, chip + gap * .74])
    fresh = rng.uniform(-.12, .13)
    vs, cs, faces = [], [], []
    for j, u in enumerate(cuts):
        # More abrasion down the middle and along the turn towards the staff rack.
        v = centre[1] + u
        track = np.exp(-((v + .35 + centre[2] * .4) / 1.28) ** 2) + .53 * np.exp(-((v - 1.62) / .63) ** 2)
        edge = abs(u / span) ** 8
        loss = (1 - edge) * (rng.uniform(-.002, .004) + .008 * track)
        if depth and abs(u - chip) < gap:
            loss += depth * np.interp(u - chip, [-gap, -shoulder, 0, gap * .74], [0, .68, 1, 0])
        b = bevel
        vs.extend([(-x, u, -z + b), (-x, u, z - b - loss), (-x + b, u, z), (x - b, u, z),
                   (x, u, z - b), (x, u, -z + b), (x - b, u, -z), (-x + b, u, -z)])
        dirt = color[0] + fresh + edge * .36 + rng.uniform(-.04, .04)
        moss = (.05 + .4 * edge) * (1 - track)
        worn = (.15 + track * rng.uniform(.72, .98)) * (1 - .75 * edge)
        for polish, rise in ((.03, .38), (.65, .01), (1, -.07), (.42, .06), (.15, .08), (0, .22), (0, .24), (0, .24)):
            cs.append((dirt + rise - .28 * worn * polish, worn * polish, moss, color[3]))
        if j:
            for i in range(8):
                a, b = (j - 1) * 8 + i, (j - 1) * 8 + (i + 1) % 8
                faces.append((a, b, b + 8, a + 8))
    # Close each end with the same four mitred corners as the bevelled blank.
    for side, start in ((-1, 0), (1, (len(cuts) - 1) * 8)):
        k = len(vs)
        vs.extend([(sx * (x - bevel), side * y, sz * (z - bevel)) for sx, sz in ((-1, -1), (-1, 1), (1, 1), (1, -1))])
        cs.extend([(.55, 0, .36, color[3])] * 4)
        faces.append(tuple(range(k, k + 4))[::side])
        for i in range(4):
            a, b = k + i, k + (i + 1) % 4
            edge = start + 2 * i
            faces.append((edge, edge + 1, b, a)[::side])
            faces.append((edge + 1, start + (2 * i + 2) % 8, b)[::side])
    r = rz(yaw)
    m.add(np.array(vs) @ r.T + centre, faces, mat, grain=r @ grain, color=cs)


def veranda_post(m, x, y, top, radius):
    """Rain collects under the drum. Traffic touches the shoulder towards the steps."""
    column(m, x, y, 0, top, r=radius, shoe="drum")
    if abs(y) > 8:
        return
    # Keep the grain and silhouette of this particular post. Work on the stone
    # and wood separately so a rub stops on the lip of the shoe.
    for stone, points, colours in zip((True, False), m.v[-2:], m.c[-2:]):
        dx, dy, z = (points - [x, y, 0]).T
        a = np.arctan2(dy, dx)
        left = np.sign(y)
        towards = np.clip((-.8 * left * dy - .6 * dx) / np.hypot(dx, dy), 0, 1)
        patch = .5 + .5 * np.sin(4 * a + 7 * x + y + np.sin(z * 6))
        if stone:
            grime = 1 - np.clip(z / .14, 0, 1)
            colours[:, 0] = .10 + .39 * grime + .22 * patch
            colours[:, 1] = .08 + towards * np.exp(-((z - .153) / .067) ** 2) * (.52 + .36 * patch)
            colours[:, 2] = .06 + (.13 + .31 * patch) * grime
        else:
            boot = np.exp(-((z - .36) / .16) ** 2)
            shoulder = np.exp(-((z - (1.24 + .08 * left)) / .38) ** 2)
            colours[:, 0] += .4 * (z < .3) + .11 * patch - .17 * towards * shoulder
            colours[:, 1] = .06 + .12 * patch + towards * (.42 * boot + .66 * shoulder)


def architrave(m, x, top):
    """Carried centre post, stepped bearing plates and exposed through keys."""
    # A bead follows the camber between the two ties. The lower quirk stays
    # dark, with a narrow catching edge at the shoulder.
    prof = [(-.097, -.044), (.097, -.044), (.131, -.026), (.139, -.008),
            (.139, .003), (.115, .012), (.115, .043), (-.115, .043),
            (-.115, .012), (-.139, .003), (-.139, -.008), (-.131, -.026)]
    path = [(x, y, top - .398 + .028 * np.cos(np.pi * y / 8)) for y in np.linspace(-4, 4, 13)]
    m.sweep(prof, path, DARK, color=(.36, .05, 0, .8))
    m.c[-1][:, 1] = np.tile([.03, .03, .08, .23, .49, .12, .06, .06, .12, .49, .23, .08], len(path))
    # Rounded returns on the hanging post and the two standing posts.
    for y in (-4, 0, 4):
        for h, radius in (((-.49, .18), (-.14, .18)) if not y else ((-.40, .19),)):
            m.lathe([(radius + dr, top + h + dz) for dr, dz in
                     ((-.016, -.047), (.009, -.030), (.015, -.015), (.015, .011), (.029, .023), (.025, .036), (-.016, .044))],
                    (x, y, 0), WORN, 16, (.36, .26, 0, .8))
        if y:
            # Thin dressed stone fillet at the junction with the column.
            m.lathe([(.219, .208), (.248, .220), (.247, .236), (.228, .254), (.181, .254)],
                    (x, y, 0), "Stone_Ashlar", 16, (.23, .29, .07, 0))

    # Draw the shoulder of each plate in elevation. A long cheek sits on each
    # outer support and a shorter reversed pair straddles the pendant.
    outline = np.array([(.11, .140), (.43, .140), (.49, .095), (.86, .095), (.90, .064), (1.11, .044),
                        (1.18, -.006), (1.14, -.050), (.78, -.050), (.72, -.098), (.44, -.098), (.41, -.14), (.11, -.14)])
    for side in (-1, 1):
        for y, sense, scale, z in ((-4, 1, 1, top - .6), (4, -1, 1, top - .6),
                                   (0, -1, .74, top - .57), (0, 1, .74, top - .57)):
            basis = np.array([[0, 0, -sense], [0, sense, 0], [1, 0, 0]])
            plate(m, outline[:, ::-1] * scale, .074, basis, (x + side * .128, y, z),
                  DARK, .009, (.16, .33, 0, .8))
            for pos, size in ((.335, .097), (.64, .066)):
                q = y + sense * pos * scale
                k = size * scale
                m.box((x + side * .164, q, z), (.056, k, k * .82), WORN, 0, .006, (.22, .26, 0, .8))
                m.box((x + side * .191, q + .13 * k, z), (.012, .012, k * .85), DARK, 0, .002, (.48, .05, 0, .8))


# The court door is 2.4 m clear. Its jamb is slim, so the papered light beside it starts behind the head of a person leaving:
# from the open exit camera a wider post and an open lattice merged with a dark figure.
OPENING, JAMB = 1.20, 1.31


def jamb(n, side):
    """The door is handled from inside. Wear also runs up the inner arris of the stop."""
    heights = [.01, .18, .33, .56, .78, .97, 1.08, 1.24, 1.45, 1.86, 2.36, 2.5, 2.71]
    upright(n, (-5, side * (OPENING + JAMB) / 2, 0), .20, JAMB - OPENING, heights, DARK, (.08, .20, 0, 1), .012)
    x, y, z = n.v[-1].T
    inside = np.clip((JAMB - abs(y)) / (JAMB - OPENING), 0, 1)
    hand = inside * np.exp(-((z - 1.18 + .32 * (x + 5) + .08 * side) / .265) ** 2)
    n.c[-1][:, 0] += .45 * np.exp(-z / .35) - .11 * hand
    n.c[-1][:, 1] += .74 * hand + .16 * np.exp(-((z - 1.3) / .5) ** 2) + .24 * inside * np.exp(-((z - .33) / .17) ** 2)


def screens(n):
    """Coped panel stops around the kickboards. They sit on the veranda face only."""
    w = (4 - .18 - JAMB) / 3
    for s in (-1, 1):
        for q in range(3):
            y = s * (JAMB + (q + .5) * w)
            # The outer stile and rail lap a rebated panel. Cleanest in the bay
            # that clears the opening, blackened by staff ends at the next post.
            col = (.13 + q * .10, .44 - .10 * q, 0, 1)
            a, b = (w - .201) / 2, .338
            c = .061
            path = [(0, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b),
                    (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (0, -b)]
            profile = [(-.021, -.008), (.021, -.008), (.018, .006), (.013, .012), (-.012, .012), (-.019, .006)]
            n.sweep(profile, [(-5.021, y + u, .48875 + v) for u, v in path], DARK, caps=False, color=col, up=(-1, 0, 0))
            for side in (-1, 1):
                yy = y + side * (a - .062)
                for z in (.211, .766):
                    n.cylinder((-5.016, yy, z), (-5.026, yy, z), .013, .011, 8, WORN, color=(.36, .17, 0, 1))
        # The low wear block seats into the jamb. The front of the shoe is
        # rounded, but no part crosses the opening or the sliding track.
        y = s * (OPENING + JAMB) / 2
        edge = [(-.043, .06), (.043, .06), (.043, .337), (.026, .365), (-.026, .365), (-.043, .337)]
        plate(n, edge, .035, [[0, 0, 1], [1, 0, 0], [0, 1, 0]], (-5.099, y, 0), DARK, .006, (.31, .47, 0, 1))
        for z in (.128, .306):
            n.cylinder((-5.113, y, z), (-5.123, y, z), .014, .012, 8, WORN, color=(.36, .18, 0, 1))
