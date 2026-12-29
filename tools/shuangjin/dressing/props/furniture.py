"""Joined furniture for rooms, shops, offices, halls and lodgings."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.dressing.kit import *  # noqa: F403

F = "Furniture"


def _pin(m, x, y, z, mat, r=.009, inward=False, n=None):
    """Proud end of a drawbore pin on the outside face of a joint. n: sides, for pins met at reading distance."""
    s = math.copysign(1, y) * (-1 if inward else 1)
    m.cylinder((x, y - s * .006, z), (x, y + s * .003, z), r, r * .86, n or (5 if r < .008 else 7), mat, color=(.31, .72, 0, 1))


def _knee(m, x, y, z, mat, run=.145, drop=.065):
    """A scalloped return cut out of the apron, shouldered into a leg on the long side."""
    cuts = ((-.04, 1), (.15, 1), (.21, .69), (.31, .53), (.48, .46), (.64, .46), (.69, .23), (.93, .16), (1., .055))
    if run < .12:
        cuts = (cuts[0], cuts[1], cuts[3], cuts[5], cuts[6], cuts[-1])
    vertices, faces, colours = [], [(3, 2, 1, 0)], []
    for i, (u, v) in enumerate(cuts):
        xx = x - math.copysign(run, x) * u
        vertices.extend((xx, y + a, z + b) for a, b in ((-.012, .008), (.012, .008), (.012, -drop * v), (-.012, -drop * v)))
        colours.extend((IN, IN, (.12, .39, 0, 1), (.12, .39, 0, 1)))
        if i:
            for j in range(4):
                a, b = 4 * i + j, 4 * i + (j + 1) % 4
                faces.append((a - 4, b - 4, b, a))
    faces.append(tuple(range(len(vertices) - 4, len(vertices))))
    m.add(vertices, faces, mat, color=colours, grain=(1, 0, 0))


def _key(m, x, y, z, mat):
    """Butterfly let into a split board, wide ends across the check."""
    ends = [(-.055, -.025), (0, -.012), (.055, -.025), (.055, .025), (0, .012), (-.055, .025)]
    vertices = [(x + a, y + b, z + c) for b in (.005, -.002) for a, c in ends]
    faces = [(0, 5, 4, 1), (1, 4, 3, 2), (6, 7, 10, 11), (7, 8, 9, 10)]
    faces += [(j, (j + 1) % 6, (j + 1) % 6 + 6, j + 6) for j in range(6)]
    m.add(vertices, faces, mat, color=HAND, grain=(1, 0, 0))


def _panel(m, x, y, z, w, h, relief=.022, back=.018):
    """Raised field in a bolection moulding, w by h over all and mitred square at the four corners.
    y is the face of the field. The moulding laps the field's edges and returns `back` behind its face, onto the board it stands on."""
    lap = .003
    m.box((x, y + back / 2, z), (w - 2 * lap, back, h - 2 * lap), WORN, 0, 0, IN, (0, 0, 1))
    vertices, faces, colours, uv = [], [], [], []
    previous = None
    depth = 0.
    for inset, out, wear in ((0., -back, .10), (0., .32 * relief, .14), (.004, .46 * relief, .18), (.014, .5 * relief, .25),
                             (.020, relief, .66), (.031, relief, .49), (.036, .8 * relief, .34), (.040, -.004, .11)):
        a, b = w / 2 - inset, h / 2 - inset
        outline = [(-a, -b), (a, -b), (a, b), (-a, b)]
        offset = len(vertices)
        yy = y - out
        vertices.extend((x + u, yy, z + v) for u, v in outline)
        colours.extend((.28 - .3 * wear, wear, 0, 1) for _ in outline)
        if previous:
            step = math.hypot(inset - last, yy - py)
            for i in range(4):
                j = (i + 1) % 4
                p, q = offset + i, offset + j
                faces.append((p - 4, q - 4, q, p))
                a0, a1 = math.dist(previous[i], previous[j]) / 2, math.dist(outline[i], outline[j]) / 2
                uv.append([(depth, -a0), (depth, a0), (depth + step, a1), (depth + step, -a1)])
            depth += step
        previous, last, py = outline, inset, yy
    m.add(vertices, faces, DARK, uvs=uv, color=colours)


def table(m, w, d, h, t=.03, leg_t=.055, n=3, mat=WORN, apron=.07, low_rail=None, splay=.0, bread=True, inset=.03):
    """Plank top with breadboard ends, aprons with shaped spandrels, tapered legs, pegs at the joints."""
    if bread:
        planks(m, (0, 0, h - t / 2), (w - .12, d, t), n, "x", mat, col=HAND, handled=True)
        for s in (-1, 1):
            m.box((s * (w / 2 - .036), 0, h - t / 2), (.072, d + .004, t * 1.02), mat, 0, .007, HAND)
    else:
        planks(m, (0, 0, h - t / 2), (w, d, t), n, "x", mat, col=HAND)
    four_legs(m, w, d, 0, h - t, leg_t, inset, splay, mat)
    rails(m, w, d, h - t - apron / 2 + .004, .032, apron, inset, leg_t, mat)
    ax, ay = w / 2 - inset - leg_t, d / 2 - inset - leg_t / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            _knee(m, sx * ax, sy * ay, h - t - apron + .004, mat, min(.15, w * .25))
            _pin(m, sx * (ax + leg_t / 2), sy * (ay + leg_t / 2), h - t - apron / 2, mat, .16 * leg_t)
    if low_rail:
        rails(m, w, d, low_rail, .026, .034, inset, leg_t, mat)
    m.top(-w / 2 + .04, -d / 2 + .04, w / 2 - .04, d / 2 - .04, h)


def rug(m, w, d, field, border, figure):
    """Felt floor cloth: border bands, a plain field worn pale along the path to the seat, corners not quite flat."""
    def h(x, y):
        return .009 + .005 * max(0.0, math.sin(x * 4.3 + 1) * math.sin(y * 5.1)) + .02 * max(0, abs(x) / (w / 2) + abs(y) / (d / 2) - 1.86)
    xs, ys = np.linspace(-w / 2, w / 2, 13), np.linspace(-d / 2, d / 2, 9)
    m.grid([[(x, y, h(x, y)) for x in xs] for y in ys], border, (.35, .4, 0, 1), .007)
    q = .86
    m.grid([[(x * q, y * (1 - (1 - q) * w / d), h(x, y) + .0035) for x in xs] for y in ys], field, (.3, .55, 0, 1), 0)
    for s in (-1, 1):
        for k in range(5):
            x = (k - 2) * w * .15
            m.box((x, s * d * .3, .0215), (.14, .14, .001), figure, 45, 0, (.3, .5, 0, 1))
    for s in (-1, 1):
        for k in range(26):
            y = -d / 2 + d * (k + .5) / 26
            m.box((s * (w / 2 + .03), y, .004), (.06, .012, .005), border, m.rng.uniform(-14, 14), 0, (.4, .3, 0, 1))


@prop("Rug_Indigo", F, flat=True)
def _(m):
    rug(m, 2.6, 1.9, INDIGO, OCHRE, FLAX)


@prop("Rug_Flax", F, flat=True)
def _(m):
    rug(m, 2.3, 1.7, FLAX, INDIGO, OCHRE)


@prop("Table_Square", F, hull="box")
def _(m):
    table(m, .96, .96, .8, low_rail=None)
    rails(m, .96, .96, .56, .024, .03)
    for x in (-.2, .2):
        for s in (-1, 1):
            m.beam((x, s * .398, .575), (x, s * .398, .7), .02, .02, WORN, .003, IN, up=(0, 1, 0))


@prop("Table_Tea", F, hull="box")
def _(m):
    table(m, .82, .82, .74, leg_t=.048, mat=DARK, low_rail=.16)
    planks(m, (0, 0, .19), (.68, .68, .016), 5, "x", DARK)
    for s in (-1, 1):
        m.box((s * .333, 0, .168), (.048, .709, .035), DARK, 0, .004, HAND)


@prop("Table_Long", F, hull="box")
def _(m):
    table(m, 1.8, .62, .78, t=.042, leg_t=.07, n=3, low_rail=.2, splay=.02)


@prop("Table_Work", F, hull="box")
def _(m):
    """Heavy bench: thick slab, dog holes, one replaced pale board, shelf below."""
    planks(m, (0, 0, .78), (1.7, .7, .07), 3, "x", WORN, b=.01, col=(.3, .6, 0, 1), mats=(WORN, PALE, WORN), handled=True)
    four_legs(m, 1.7, .7, 0, .745, .09, .06, .015, DARK)
    rails(m, 1.7, .7, .24, .04, .06, .06, .09, DARK)
    planks(m, (0, 0, .285), (1.45, .5, .02), 4, "x", WORN, gap=.012)
    for x in (-.6, -.3):
        m.cylinder((x, -.24, .80), (x, -.24, .86), .012, .014, 8, PALE, color=HAND)
        m.cylinder((x, -.24, .842), (x, -.24, .855), .019, .018, 10, DARK, color=HAND)
    rails(m, 1.7, .7, .707, .052, .084, .06, .09, DARK)
    for s in (-1, 1):
        m.box((s * .716, 0, .254), (.074, .519, .05), DARK, 0, .005, HAND)
        for z in (.24, .70):
            _pin(m, s * .748, -.293, z, PALE, .013)
    m.top(-.8, -.3, .8, .3, .815)
    m.top(-.6, -.2, .6, .2, .295)


@prop("Table_Low", F, hull="box")
def _(m):
    table(m, .92, .56, .32, t=.026, leg_t=.045, apron=.05, mat=LACQ)


@prop("Table_Side", F, hull="box")
def _(m):
    table(m, .46, .46, .78, t=.024, leg_t=.036, n=2, mat=DARK, low_rail=.14, inset=.015)
    planks(m, (0, 0, .165), (.36, .36, .014), 3, "x", DARK)
    for s in (-1, 1):
        m.box((s * .174, 0, .148), (.039, .394, .027), DARK, 0, .004, HAND)


@prop("Desk", F, hull="box")
def _(m):
    """Scholar's desk with upturned ends and two drawers."""
    planks(m, (0, 0, .8), (1.5, .68, .032), 2, "x", DARK, gap=.002, col=HAND, handled=True)
    for s in (-1, 1):
        m.sweep([(-.34, -.016), (.34, -.016), (.34, .016), (-.34, .016)], smooth([(s * .72, 0, .8), (s * .79, 0, .812), (s * .83, 0, .85)], 3), DARK, color=HAND)
    four_legs(m, 1.44, .64, 0, .785, .055, .03, 0, DARK)
    rails(m, 1.44, .64, .72, .02, .13, .03, .055, DARK)
    for x in (-.34, .34):
        m.box((x, -.27, .72), (.5, .022, .098), WORN, 0, .006, HAND)
        ring_pull(m, x, -.281, .725)
    rails(m, 1.44, .64, .1, .03, .035, .03, .055, DARK, "y")
    for x in (-.34, .34):
        m.cylinder((x, -.28, .725), (x, -.297, .725), .008, .007, 9, BRONZE, color=HAND)
        m.cylinder((x, -.294, .725), (x, -.3, .725), .011, .008, 9, BRONZE, color=HAND)
        for y in (-.263, .263):
            _knee(m, math.copysign(.635, x), y, .655, DARK)
            _pin(m, math.copysign(.6625, x), math.copysign(.29, y), .705, WORN)
    for z in (.662, .778):
        m.box((0, -.27, z), (1.29, .03, .019), DARK, 0, .004, HAND)
        m.box((0, .273, z), (1.29, .021, .022), DARK, 0, .004, IN)
    for x in (-.57, -.19, .19, .57):
        m.box((x, .272, .72), (.034, .016, .10), DARK, 0, .003, IN)
        _pin(m, x, .28, .72, WORN, .006)
    m.box((0, -.267, .72), (.073, .039, .108), DARK, 0, .006, IN)
    m.top(-.68, -.28, .68, .28, .816)


@prop("Table_Altar", F, hull="box")
def _(m):
    planks(m, (0, 0, 1.0), (1.8, .46, .045), 1, "x", LACQ, col=HAND)
    for s in (-1, 1):
        m.sweep([(-.23, -.022), (.23, -.022), (.23, .022), (-.23, .022)], smooth([(s * .88, 0, 1.0), (s * .96, 0, 1.015), (s * 1.0, 0, 1.07)], 3), LACQ, color=HAND)
        for y in (-.17, .17):
            leg(m, s * .72, y, 0, .978, .06, .05, mat=LACQ)
        m.box((s * .72, 0, .07), (.075, .4, .05), LACQ, 0, .008, IN)
        m.box((s * .72, 0, .5), (.026, .29, .72), LACQ, 0, .004, IN)
        m.box((s * .72, -.0, .5), (.034, .12, .3), CINNABAR, 0, .008, IN)
    for y in (-.17, .17):
        m.beam((-.69, y, .925), (.69, y, .925), .022, .09, LACQ, .006, IN)
        for s in (-1, 1):
            m.box((s * .6, y, .85), (.16, .02, .07), LACQ, 0, .012, IN)
    m.top(-.86, -.19, .86, .19, 1.0225)


@prop("Table_Offering", F, hull="box")
def _(m):
    table(m, 1.2, .6, .82, mat=LACQ, n=2, low_rail=.2)
    m.box((0, -.262, .7), (1.0, .012, .05), CINNABAR, 0, .003, IN)


@prop("Counter_Shop", F, hull="box")
def _(m):
    """Panelled counter. The shopper's side is polished where hands and parcels cross it."""
    planks(m, (0, 0, .96), (1.8, .62, .05), 2, "x", WORN, col=(.15, .8, 0, 1), b=.01, handled=True)
    for x in (-.84, -.28, .28, .84):
        leg(m, x, -.24, 0, .935, .07, mat=DARK)
    for x in (-.84, .84):
        leg(m, x, .24, 0, .935, .07, mat=DARK)
    for z, h in ((.07, .1), (.88, .09)):
        m.beam((-.8, -.24, z), (.8, -.24, z), .045, h, DARK, .006, IN)
    for x in (-.56, 0, .56):
        m.box((x, -.222, .475), (.5, .018, .74), WORN, 0, .003, IN)
    for s in (-1, 1):
        m.box((s * .84, 0, .47), (.02, .44, .8), WORN, 0, .003, IN)
    planks(m, (0, .03, .42), (1.62, .44, .02), 3, "x", WORN, handled=True)
    # The inner edge of the shelf bears on four side runners. Two knees tie them back into the front stiles.
    for s in (-1, 1):
        m.box((s * .81, .018, .383), (.052, .456, .062), DARK, 0, .006, IN)
        m.box((s * .81, .005, .909), (.054, .494, .06), DARK, 0, .005, IN)
        m.box((s * .28, -.003, .384), (.046, .448, .060), DARK, 0, .005, IN)
        m.beam((s * .28, -.217, .167), (s * .28, .156, .37), .037, .047, DARK, .005, IN)
        m.box((s * .28, -.202, .485), (.049, .026, .736), DARK, 0, .004, IN)
        for z in (.172, .38, .79):
            _pin(m, s * .28, -.189, z, WORN, inward=True)
        for z in (.38, .9):
            _pin(m, s * .84, .275, z, WORN)
    m.box((0, .218, .382), (1.675, .045, .059), DARK, 0, .005, HAND)
    m.box((0, .241, .904), (1.676, .046, .071), DARK, 0, .005, IN)
    m.box((0, -.201, .765), (1.66, .032, .051), DARK, 0, .004, IN)
    for x in (-.28, .28):
        m.box((x, .24, .382), (.032, .011, .033), WORN, 0, .002, HAND)
    # A replacement strip beside the tenon where a package bruised the runner.
    scarf = [(-.568, .367), (-.403, .367), (-.381, .399), (-.549, .399)]
    m.add([(x, y, z) for y in (.237, .245) for x, z in scarf],
          [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)],
          WORN, color=HAND, grain=(1, 0, 0))
    for x in (-.54, -.41):
        _pin(m, x, .245, .383, DARK, .005)
    for x in (-.56, 0., .56):
        _panel(m, x, -.245, .4775, .36, .56, .014, .016)      # even margins to the stiles and to both rails
    for x in (-.84, -.28, .28, .84):
        for z in (.073, .88):
            _pin(m, x, -.275, z, WORN, .011, n=12)
    m.top(-.84, -.26, .84, .26, .985)
    m.top(-.74, -.1, .74, .2, .43)


@prop("Counter_End", F, hull="box")
def _(m):
    planks(m, (0, 0, .96), (.9, .62, .05), 2, "x", WORN, col=(.15, .7, 0, 1), b=.01)
    for x in (-.39, .39):
        for y in (-.24, .24):
            leg(m, x, y, 0, .935, .07, mat=DARK)
        m.box((x, 0, .5), (.02, .42, .82), WORN, 0, .003, IN)
    m.box((0, -.23, .5), (.72, .02, .82), WORN, 0, .003, IN)
    m.box((0, -.245, .5), (.54, .02, .6), WORN, 0, .012, IN)
    m.top(-.4, -.26, .4, .26, .985)


@prop("Counter_Flap", F, hull="box")
def _(m):
    """Lift-up flap, propped open: the way behind the counter."""
    m.box((.0, .28, 1.24), (.7, .035, .56), WORN, 0, .008, HAND)
    m.beam((.33, .0, .0), (.33, .0, .935), .05, .05, DARK, .006, IN)
    m.beam((-.33, .0, .0), (-.33, .0, .935), .05, .05, DARK, .006, IN)
    for x in (-.25, .25):
        m.box((x, .262, .985), (.05, .012, .06), IRON, 0, .002, IN)


@prop("Counter_Teller", F, hull="box")
def _(m):
    """High counter with a turned rail and a paper-passing gap."""
    planks(m, (0, 0, 1.12), (1.6, .6, .05), 2, "x", DARK, col=HAND, b=.01, handled=True)
    m.box((0, -.2, .55), (1.5, .03, 1.08), DARK, 0, .004, IN)
    for s in (-1, 1):
        m.box((s * .74, 0, .55), (.04, .46, 1.08), DARK, 0, .006, IN)
    for i in range(13):
        x = -.72 + i * .12
        if abs(x) < .2:
            continue
        m.cylinder((x, -.2, 1.145), (x, -.2, 1.72), .014, .014, 7, WORN, color=IN, rings=2, bulge=.35)
    m.beam((-.76, -.2, 1.74), (.76, -.2, 1.74), .04, .045, DARK, .006, HAND)
    # Three equal lights between four stiles. An 18 mm margin runs all round each moulding.
    pitch, wide = .748 * 2 / 3, .41
    for x in (-pitch, 0, pitch):
        _panel(m, x, -.232, .559, wide, .837)
        # A short upper light divided off from the long panel by a rail, pinned where it meets the moulding.
        m.box((x, -.24, .744), (wide - .074, .023, .043), DARK, 0, .005, HAND)
        for s in (-1, 1):
            _pin(m, x + s * .142, -.2515, .744, WORN, .0075, n=12)
    for x in (-1.5 * pitch, -.5 * pitch, .5 * pitch, 1.5 * pitch):
        m.box((x, -.23, .564), (.053, .045, 1.042), DARK, 0, .006, IN)
        for z in (.087, 1.031):
            _pin(m, x, -.2525, z, WORN, .011, n=12)
    for z in (.087, 1.031):
        m.box((0, -.227, z), (1.494, .042, .071), DARK, 0, .007, IN)
    m.box((0, -.241, 1.084), (1.556, .043, .036), DARK, 0, .006, HAND)
    # The old split stops under the rail. The key spans the grain, away from the other two sound panels.
    for a, b in (((.043, .171), (.036, .265)), ((.036, .265), (.038, .414)), ((.038, .414), (.029, .486))):
        m.beam((a[0], -.232, a[1]), (b[0], -.232, b[1]), .003, .002, DARK, color=(.6, .04, 0, 1))
    _key(m, .037, -.232, .363, DARK)
    m.top(-.7, -.12, .7, .24, 1.145)


# -- seats ------------------------------------------------------------------------------------------------------------
@prop("Stool_Square", F, hull="box")
def _(m):
    planks(m, (0, 0, .455), (.36, .36, .03), 2, "x", WORN, col=(.1, .8, 0, 1), b=.008, handled=True)
    four_legs(m, .36, .36, 0, .44, .038, .02, .02)
    rails(m, .36, .36, .413, .021, .062, .02, .038)
    rails(m, .38, .38, .14, .02, .024, .02, .038)
    for sx in (-1, 1):
        for sy in (-1, 1):
            _pin(m, sx * .142, sy * .161, .41, WORN, .006)
            _pin(m, sx * .154, sy * .171, .14, WORN, .005)
    m.top(-.15, -.15, .15, .15, .47)


@prop("Stool_Drum", F, hull="box")
def _(m):
    m.lathe([(.001, .43), (.12, .43), (.165, .425), (.172, .41), (.165, .395)][::-1], (0, 0, 0), DARK, 20, HAND)
    for i in range(5):
        a = 2 * math.pi * i / 5
        p = smooth([(.15 * math.cos(a), .15 * math.sin(a), .4), (.195 * math.cos(a), .195 * math.sin(a), .23), (.15 * math.cos(a), .15 * math.sin(a), .04)], 4)
        m.sweep([(-.02, -.012), (.02, -.012), (.02, .012), (-.02, .012)], p, DARK, color=IN, up=(math.cos(a), math.sin(a), .01))
    torus(m, (0, 0, .03), .152, .018, DARK, n=20)
    torus(m, (0, 0, .385), .152, .014, DARK, n=20)
    m.top(-.1, -.1, .1, .1, .43)


@prop("Stool_Work", F, hull="box")
def _(m):
    """Three-legged workman's stool with an adzed seat."""
    m.lathe([(.001, .33), (.109, .333), (.15, .335), (.165, .344), (.17, .35), (.168, .366),
             (.165, .375), (.1, .372), (.001, .366)], (0, 0, 0), WORN, 14, (.35, .8, 0, 1))
    m.c[-1][m.v[-1][:, 2] <= .35] = (.21, .23, 0, 1)
    rungs = []
    for i in range(3):
        a = 2 * math.pi * i / 3 + .4
        u, v = math.cos(a), math.sin(a)
        m.cylinder((.2 * u, .2 * v, 0), (.09 * u, .09 * v, .345), .017, .022, 8, WORN, color=IN)
        m.cylinder((.104 * u, .104 * v, .3), (.09 * u, .09 * v, .34), .025, .033, 7, WORN, color=(.28, .2, 0, 1))
        m.cylinder((.082 * u, .082 * v, .363), (.082 * u, .082 * v, .373), .014, .012, 6, WORN, color=(.5, .26, 0, 1))
        rungs.append((.156 * u, .156 * v, .138))
    for p, q in zip(rungs, rungs[1:] + rungs[:1]):
        m.cylinder(p, q, .011, .011, 6, WORN, caps=False, color=HAND, rings=2, bulge=-.2)
    m.top(-.1, -.1, .1, .1, .372)


def _bench_frame(m, x, y, z, t, lower, mat):
    """Bearers under the slab and a wedged tenon on each end of the long stretcher."""
    for s in (-1, 1):
        m.box((s * x, 0, z - .018), (t * 1.46, 2 * y + t * 1.28, .045), mat, 0, .006, IN)
        m.box((s * (x + .048), 0, lower), (.04, .023, .036), mat, color=HAND)
        # Tapered key driven from above, the narrow end visible beneath the stretcher.
        m.sweep([(-.006, -.009), (.006, -.009), (.006, .009), (-.006, .009)],
                [(s * (x + .054), 0, lower - .03), (s * (x + .054), 0, lower + .039)],
                WORN, color=HAND, scale=lambda t: .62 + .38 * t)
        m.box((0, s * y, z - .018), (2 * x, .022, .048), mat, color=IN)
        for side in (-1, 1):
            _knee(m, side * (x - .35 * t), s * y, z - .041, mat, .113, .05)
            _pin(m, side * (x + .004), s * (y + .64 * t), z - .021, WORN, .007)


@prop("Bench", F, hull="box")
def _(m):
    planks(m, (0, 0, .455), (1.15, .27, .045), 1, "x", WORN, b=.01, col=(.12, .85, 0, 1), handled=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg(m, sx * .42, sy * .075, 0, .433, .045, splay=(sx * .06, sy * .07))
        m.beam((sx * .445, -.11, .2), (sx * .445, .11, .2), .025, .035, WORN, .004, IN)
    m.beam((-.44, 0, .2), (.44, 0, .2), .025, .04, WORN, .004, IN)
    _bench_frame(m, .42, .075, .433, .045, .2, WORN)
    m.top(-.5, -.11, .5, .11, .478)


@prop("Bench_Long", F, hull="box")
def _(m):
    planks(m, (0, 0, .44), (1.9, .32, .055), 1, "x", WORN, b=.012, col=(.15, .85, 0, 1), handled=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg(m, sx * .74, sy * .1, 0, .413, .06, splay=(sx * .05, sy * .05), mat=DARK)
        m.beam((sx * .755, -.13, .18), (sx * .755, .13, .18), .03, .045, DARK, .004, IN)
    m.beam((-.75, 0, .18), (.75, 0, .18), .03, .05, DARK, .004, IN)
    _bench_frame(m, .74, .1, .413, .06, .18, DARK)
    m.top(-.85, -.13, .85, .13, .468)


@prop("Chair_Yoke", F, hull="box")
def _(m):
    """Official's chair: yoke rail, S-curved splat, footrest worn at the middle."""
    planks(m, (0, 0, .48), (.54, .44, .028), 2, "x", DARK, b=.007, col=HAND)
    four_legs(m, .54, .44, 0, .466, .04, .012, 0, DARK)
    rails(m, .54, .44, .43, .018, .055, .012, .04, DARK)
    rails(m, .54, .44, .14, .024, .03, .012, .04, DARK)
    for s in (-1, 1):
        m.cylinder((s * .238, .185, .48), (s * .232, .235, 1.08), .017, .015, 9, DARK, color=HAND, rings=3)
    m.sweep([(-.017, -.014), (.017, -.014), (.017, .014), (-.017, .014)],
            smooth([(-.32, .225, 1.09), (-.24, .235, 1.085), (-.1, .24, 1.12), (0, .24, 1.135), (.1, .24, 1.12), (.24, .235, 1.085), (.32, .225, 1.09)], 3),
            DARK, color=(.1, .7, 0, 1))
    m.sweep([(-.075, -.006), (.075, -.006), (.075, .006), (-.075, .006)], smooth([(0, .19, .49), (0, .235, .7), (0, .2, .92), (0, .235, 1.115)], 4),
            WORN, color=IN, up=(0, 1, 0))
    m.top(-.2, -.16, .2, .16, .494)


@prop("Chair_Elder", F, hull="box")
def _(m):
    """Broad armchair for the head of a room, with a flax cushion."""
    planks(m, (0, 0, .47), (.66, .54, .032), 2, "x", LACQ, col=HAND)
    four_legs(m, .66, .54, 0, .455, .055, .01, 0, LACQ)
    rails(m, .66, .54, .4, .022, .075, .01, .055, LACQ)
    rails(m, .66, .54, .08, .03, .035, .01, .055, LACQ)
    for z, w in ((.72, .66), (1.02, .42)):
        m.beam((-w / 2, .235, z), (w / 2, .235, z), .034, .045, LACQ, .008, HAND)
    for x in (-.3, -.19, .19, .3):
        m.beam((x, .235, .486), (x, .235, .72 if abs(x) > .25 else 1.0), .03, .03, LACQ, .004, IN, up=(0, 1, 0))
    m.box((0, .235, .75), (.24, .016, .42), WORN, 0, .008, IN)
    m.box((0, .226, .8), (.12, .01, .14), "Stone_Pale", 0, .003, IN)
    for s in (-1, 1):
        m.beam((s * .3, -.25, .72), (s * .3, .235, .72), .034, .04, LACQ, .008, (.1, .7, 0, 1))
        for y in (-.23, 0):
            m.beam((s * .3, y, .486), (s * .3, y, .7), .028, .028, LACQ, .004, IN, up=(0, 1, 0))
    folded(m, (0, -.02, .486), (.5, .44, .04), FLAX, 1)


@prop("Cushion", F, flat=True)
def _(m):
    """Round straw seat, coiled and stitched."""
    for k, z in enumerate((.016, .046)):
        for r in ((.205, .17, .135, .1, .065, .025) if z > .03 else (.21, .175)):
            torus(m, (0, 0, z), r, .018, STRAW, n=18, k=6)
    m.top(-.12, -.12, .12, .12, .064)


@prop("Mat_Reed", F, flat=True)
def _(m):
    n = 15
    for i in range(n):
        x = -.45 + .9 * (i + .5) / n
        m.box((x, 0, .006 + .0015 * (i % 2)), (.9 / n - .002, 1.84, .008), STRAW, 0, 0, (.1 + .1 * m.rng.random(), .3, 0, 1), (0, 1, 0))
    for s in (-1, 1):
        m.box((0, s * .925, .0075), (.93, .05, .013), INDIGO, 0, .003, IN)
    m.top(-.4, -.8, .4, .8, .013)


# -- beds ---------------------------------------------------------------------------------------------------------------
def quilt(m, x0, x1, y0, y1, z, mat, h=.1, over=.12, turned=True):
    """Padded quilt thrown over a bed: puffy, wrinkled, one long side falling over the edge."""
    R, C = 14, 25
    g = np.zeros((R, C, 3))
    for r in range(R):
        for k in range(C):
            u, v = k / (C - 1), r / (R - 1)
            puff = h * (.75 + .34 * math.sin(u * 8.4 + 1.3 * math.sin(v * 5)) * math.sin(v * 6 + 1) + .26 * math.sin(v * 13 + u * 7))
            edge = min(1, min(u, 1 - u) * 9, (1 - v) * 7)
            x, y, zz = x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, z + puff * max(.25, edge)
            if r == 0:
                y, zz = y0 - .035, z - over * (1 + .2 * math.sin(u * 12))
            if r == 1:
                y, zz = y0 - .04, z + .02
            g[r, k] = (x, y, zz)
    m.grid(g, mat, IN, .012)


@prop("Bed_Canopy", F, hull=[((0, 0, .25), (2.1, 1.3, .5)), ((0, .62, 1.1), (2.1, .06, 1.2))])
def _(m):
    """Married couple's bed: six posts, open lattice rails, looped curtains, one quilt half turned back."""
    planks(m, (0, 0, .4), (2.0, 1.2, .03), 6, "x", WORN)
    for x in (-1.0, 1.0):
        for y in (-.6, .6):
            leg(m, x, y, 0, 2.08, .062, mat=LACQ)
    for x in (-.5, .5):
        leg(m, x, -.6, .42, 2.08, .045, mat=LACQ)
    for y in (-.6, .6):
        m.beam((-1, y, .36), (1, y, .36), .05, .16, LACQ, .008, IN)
        m.beam((-1.03, y, 2.06), (1.03, y, 2.06), .05, .07, LACQ, .008, IN)
    for x in (-1, 1):
        m.beam((x, -.6, .36), (x, .6, .36), .05, .16, LACQ, .008, IN)
        m.beam((x, -.63, 2.06), (x, .63, 2.06), .05, .07, LACQ, .008, IN)
        for z in (.52, .88):
            m.beam((x, -.57, z), (x, .57, z), .024, .03, LACQ, .004, IN)
        for i in range(1, 7):
            m.beam((x, -.57 + i * 1.14 / 7, .52), (x, -.57 + i * 1.14 / 7, .88), .016, .016, LACQ, 0, IN, up=(1, 0, 0))
    frame(m, (0, .46), 1.94, .5, .035, .03, LACQ, .6)
    lattice(m, (0, .48), 1.88, .46, 12, 3, .014, .016, LACQ, .6)
    for s in (-1, 1):
        frame(m, (s * .74, .46), .46, .38, .03, .026, LACQ, -.6)
        lattice(m, (s * .74, .48), .42, .34, 4, 3, .012, .014, LACQ, -.6)
        g = []                                                    # curtain gathered to the post
        for r in range(9):
            q = 1 - r / 8
            w = .5 - .34 * math.exp(-((q - .55) / .22) ** 2)
            g.append([(s * (.95 - w * (k / 10)), -.63 - .02 * math.sin(k * 2.1 + r * .2) * (1 if q > .1 else .4), 2.02 - q * 1.5) for k in range(11)])
        m.grid(np.array(g) if s < 0 else np.array(g)[:, ::-1], FLAX, IN, .003)
        torus(m, (s * .86, -.63, 1.2), .09, .008, OCHRE, n=12, k=5)
    planks(m, (0, 0, 2.1), (2.1, 1.3, .014), 5, "x", LACQ)
    m.box((0, 0, .45), (1.94, 1.14, .07), STRAW, 0, .02, IN)
    folded(m, (0, 0, .485), (1.92, 1.12, .025), FLAX, 1)
    quilt(m, -.55, .92, -.56, .5, .51, INDIGO)
    m.box((.0, 0, .0), (.001, .001, .001), INDIGO)
    folded(m, (-.76, .05, .51), (.2, .62, .1), OCHRE, 1)
    m.box((0, -.78, .1), (1.2, .28, .04), WORN, 0, .008, HAND)      # foot board step
    for x in (-.52, .52):
        m.box((x, -.78, .04), (.05, .24, .08), WORN, 0, .005, IN)
    m.top(-.9, -.5, .9, .5, .52)


def cot(m, mat_quilt, posts=.0):
    planks(m, (0, 0, .38), (1.95, .92, .028), 5, "x", WORN, gap=.012)
    four_legs(m, 1.98, .94, 0, .365, .065, .0, 0, DARK)
    rails(m, 1.98, .94, .33, .035, .08, .0, .065, DARK)
    m.box((0, 0, .425), (1.92, .88, .06), STRAW, 0, .018, IN)
    folded(m, (0, 0, .455), (1.9, .86, .02), FLAX, 1)
    m.cylinder((-.82, -.24, .53), (-.82, .24, .53), .062, .062, 10, FLAX, color=IN, rings=2, bulge=.12)


@prop("Bed_Plank", F, hull=[((0, 0, .25), (2.0, .95, .5))])
def _(m):
    cot(m, INDIGO)
    quilt(m, -.55, .92, -.4, .38, .475, INDIGO)
    m.box((-.99, 0, .55), (.035, .9, .34), DARK, 0, .008, IN)


@prop("Bed_Made", F, hull=[((0, 0, .25), (2.0, .95, .5))])
def _(m):
    """A guest bed made up: quilt folded in three at the foot, clean sheet."""
    cot(m, OCHRE)
    folded(m, (.62, 0, .475), (.52, .8, .2), (INDIGO, INDIGO, FLAX), 3)
    m.box((-.99, 0, .55), (.035, .9, .34), DARK, 0, .008, IN)


@prop("Pallet", F, flat=True)
def _(m):
    m.box((0, 0, .035), (1.85, .78, .07), STRAW, 0, .02, IN)
    folded(m, (0, 0, .07), (1.8, .76, .02), FLAX, 1)
    quilt(m, -.3, .88, -.34, .34, .09, OCHRE, .05, .03)
    m.cylinder((-.78, -.18, .13), (-.78, .18, .13), .05, .05, 9, INDIGO, color=IN, rings=2, bulge=.1)


@prop("Bedding_Roll", F)
def _(m):
    bolt(m, (0, 0, .14), .74, .14, OCHRE, core=False, tail=.05)
    for x in (-.2, .2):
        torus(m, (x, 0, .14), .144, .008, ROPE, axis="x", n=16, k=5)


@prop("Cradle", F, hull="box")
def _(m):
    for s in (-1, 1):
        m.sweep([(-.02, -.018), (.02, -.018), (.02, .018), (-.02, .018)], [(s * .32, .3 * math.sin(a), .33 - .3 * math.cos(a)) for a in np.linspace(-.95, .95, 9)], WORN, color=HAND, up=(1, 0, 0))
        m.box((s * .36, 0, .38), (.024, .4, .36), WORN, 0, .008, IN)
        m.sweep([(-.012, -.13), (.012, -.13), (.012, .13), (-.012, .13)], [(-.37, s * .19, .36), (.37, s * .19, .36)], WORN, color=IN)
    planks(m, (0, 0, .22), (.72, .36, .02), 3, "x", WORN)
    folded(m, (0, 0, .23), (.66, .32, .1), (FLAX, OCHRE), 2)


# -- storage ----------------------------------------------------------------------------------------------------------
def chest(m, w, d, h, mat=WORN, lid=True, strap=IRON):
    t = .024
    for s in (-1, 1):
        planks(m, (0, s * (d / 2 - t / 2), .05 + (h - .09) / 2), (w, t, h - .09), 1, "x", mat, b=.004)
        m.box((s * (w / 2 - t / 2), 0, .05 + (h - .09) / 2), (t, d - 2 * t, h - .09), mat, 0, .004, IN)
        for k in range(4):                                       # dovetails at the front corners
            z = .1 + (h - .18) * k / 3
            m.box((s * (w / 2 - .012), -d / 2 - .0012, z), (.024, .004, .045), PALE, 0, 0, IN)
    m.box((0, 0, .06), (w - .04, d - .04, .02), mat, 0, 0, IN)
    m.box((0, 0, .025), (w + .02, d + .02, .05), DARK, 0, .008, IN)
    if lid:
        planks(m, (0, 0, h - .02), (w + .03, d + .03, .036), 2, "x", mat, b=.01, col=HAND)
    if strap:
        for s in (-1, 1):
            m.box((s * w * .33, -d / 2 - .004, h * .5), (.03, .006, h - .1), strap, 0, .001, (.3, .3, 0, 1))
        m.box((0, -d / 2 - .006, h - .1), (.1, .01, .12), BRONZE, 0, .004, (.2, .5, 0, 1))
        m.cylinder((-.03, -d / 2 - .02, h - .115), (.03, -d / 2 - .02, h - .115), .006, .006, 7, BRONZE, color=IN)


@prop("Chest_Clothes", F, hull="box")
def _(m):
    chest(m, .94, .5, .54, LACQ)
    m.top(-.42, -.22, .42, .22, .538)


@prop("Chest_Small", F, hull="box")
def _(m):
    chest(m, .52, .34, .32, WORN)
    m.top(-.22, -.14, .22, .14, .318)


@prop("Chest_Open", F, hull=[((0, 0, .27), (.96, .52, .54))])
def _(m):
    """Lid thrown back, winter clothes half unpacked."""
    chest(m, .94, .5, .54, WORN, lid=False)
    m.box((0, .33, .74), (.96, .036, .5), WORN, _tilt(-12), .008, HAND)
    folded(m, (-.2, 0, .3), (.4, .4, .2), (INDIGO, FLAX, OCHRE, FLAX), 4)
    folded(m, (.24, -.02, .3), (.38, .38, .12), (FLAX, INDIGO), 3)
    hang(m, .34, .3, OCHRE, z=.52, y=-.262, x=.22, folds=2, amp=.014, rows=5)
    m.grid([[(.05 + .034 * k, -.26 + .06 * r, .525 + .012 * math.sin(k + r)) for k in range(11)] for r in range(5)], OCHRE, IN, .004)


def _tilt(deg):
    a = math.radians(deg)
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


@prop("Strongbox", F, hull="box")
def _(m):
    chest(m, .62, .42, .44, DARK)
    for x in (-.29, 0, .29):
        m.box((x, 0, .425), (.045, .46, .008), IRON, 0, .002, (.3, .4, 0, 1))
        for y in (-.18, 0, .18):
            m.cylinder((x, y, .425), (x, y, .435), .009, .006, 7, IRON, color=HAND)
    m.box((0, -.225, .3), (.06, .03, .07), BRONZE, 0, .006, HAND)


def cabinet(m, w, d, h, mat, ajar=0.0, doors=True):
    t = .028
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg(m, sx * (w / 2 - .022), sy * (d / 2 - .022), 0, h - .02, .044, mat=mat)
        m.box((sx * (w / 2 - .024), 0, h / 2 + .04), (.014, d - .08, h - .16), mat, 0, .002, IN)
    m.box((0, d / 2 - .02, h / 2 + .04), (w - .08, .012, h - .16), mat, 0, 0, IN)
    for z, th in ((h - .012, .036), (.12, .03)):
        m.box((0, 0, z), (w + (.05 if z > 1 else -.02), d + (.05 if z > 1 else -.02), th), mat, 0, .01, IN)
    m.beam((-w / 2 + .04, -d / 2 + .02, h - .07), (w / 2 - .04, -d / 2 + .02, h - .07), .03, .07, mat, .004, IN)
    m.box((0, -d / 2 + .02, .07), (w - .08, .018, .06), mat, 0, .006, IN)
    for z in (.45 * h, .72 * h):
        m.box((0, 0, z), (w - .07, d - .06, .018), mat, 0, 0, IN)
    if doors:
        for s in (-1, 1):
            dw = w / 2 - .048
            ang = -s * (ajar if s > 0 else ajar * .12)
            c, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            hx, hy = s * (w / 2 - .046), -d / 2 + .014
            r = rot_z(ang)
            o = np.array([hx, hy, 0]) + r @ np.array([-s * dw / 2, 0, 0])
            z0, zh = .14, h - .25
            for k in (-1, 1):
                m.box(o + r @ np.array([k * (dw / 2 - .022), 0, z0 + zh / 2]), (.044, .024, zh), mat, r, .004, IN)
            for z in (z0 + .022, z0 + zh * .62, z0 + zh - .022):
                m.box(o + (0, 0, z), (dw - .088, .024, .044), mat, r, .004, IN)
            m.box(o + (0, 0, z0 + zh / 2), (dw - .08, .01, zh - .06), WORN, r, 0, IN)
            p = o + r @ np.array([-s * (dw / 2 - .03), -.014, h * .52])
            m.cylinder(p, p + r @ np.array([0, -.005, 0]), .042, .042, 14, BRONZE, color=(.25, .4, 0, 1))
            m.box(p + r @ np.array([s * .004, -.012, -.02]), (.008, .008, .05), BRONZE, r, .002, HAND)


@prop("Cabinet_Tall", F, hull="box")
def _(m):
    cabinet(m, 1.0, .48, 1.82, DARK)


@prop("Cabinet_Ajar", F, hull=[((0, 0, .9), (1.0, .48, 1.8))])
def _(m):
    cabinet(m, 1.0, .48, 1.82, LACQ, ajar=62)
    for z, mats in ((.83, (INDIGO, FLAX, FLAX)), (1.325, (OCHRE, FLAX))):
        folded(m, (.2, .02, z), (.4, .36, .2), mats, len(mats))
        folded(m, (-.22, .02, z), (.38, .36, .14), mats[::-1], len(mats))


@prop("Cabinet_Low", F, hull="box")
def _(m):
    cabinet(m, .92, .44, .84, WORN)
    m.top(-.42, -.18, .42, .18, .846)


def shelving(m, w, d, h, tiers, mat=WORN, back=False, brace=True):
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg(m, sx * (w / 2 - .022), sy * (d / 2 - .022), 0, h, .044, mat=mat)
        for z in tiers:
            m.beam((sx * (w / 2 - .022), -d / 2 + .04, z - .03), (sx * (w / 2 - .022), d / 2 - .04, z - .03), .024, .036, mat, .003, IN)
    for z in tiers:
        planks(m, (0, 0, z - .009), (w - .012, d - .008, .02), 2, "x", mat, col=HAND)
        m.beam((-w / 2 + .04, -d / 2 + .02, z - .036), (w / 2 - .04, -d / 2 + .02, z - .036), .022, .034, mat, .003, IN)
        m.top(-w / 2 + .05, -d / 2 + .02, w / 2 - .05, d / 2 - .03, z + .001)
    if back:
        planks(m, (0, d / 2 - .008, h / 2 + .03), (w - .06, .012, h - .1), 1, "x", mat)
    elif brace:
        for s in (-1, 1):
            m.beam((-s * (w / 2 - .04), d / 2 - .008, tiers[0]), (s * (w / 2 - .04), d / 2 - .008 - .009 * (s > 0), h - .06), .016, .03, mat, .002, IN, up=(0, 1, 0))
        for z in tiers:
            for s in (-1, 1):
                x = s * (w / 2 - .044)
                y = -d / 2 + .02
                _knee(m, x, y, z - .05, mat, .094, .054)
                _pin(m, x - s * .021, y - .011, z - .036, mat, .006)
            m.box((0, d / 2 - .046, z - .032), (w - .048, .025, .032), mat, color=IN)


@prop("Shelf_Tall", F, hull="box")
def _(m):
    shelving(m, 1.3, .38, 1.94, (.18, .6, 1.02, 1.44, 1.86))


@prop("Shelf_Low", F, hull="box")
def _(m):
    shelving(m, 1.3, .42, .94, (.16, .52, .9))


@prop("Shelf_Heavy", F, hull="box")
def _(m):
    """Store-room staging for chests and jars."""
    w, d = 2.0, .66
    for x in (-.95, 0, .95):
        for y in (-.28, .28):
            leg(m, x, y, 0, 2.1, .08, mat=DARK)
        for z in (.22, 1.0, 1.78):
            m.beam((x, -.28, z - .05), (x, .28, z - .05), .06, .08, DARK, .006, IN)
    for z in (.22, 1.0, 1.78):
        planks(m, (0, 0, z + .005), (w, d, .034), 4, "x", WORN, gap=.012)
        m.top(-.92, -.28, .92, .26, z + .023)


@prop("Shelf_Wall", F, mount="wall", top_only=True)
def _(m):
    planks(m, (0, -.13, 0), (1.1, .24, .026), 1, "x", WORN, col=HAND)
    for x in (-.4, .4):
        m.box((x, -.02, -.1), (.035, .03, .2), WORN, 0, .004, IN)
        m.sweep([(-.012, -.014), (.012, -.014), (.012, .014), (-.012, .014)], smooth([(x, -.03, -.18), (x, -.09, -.11), (x, -.2, -.02)], 3), WORN, color=IN)
    m.top(-.5, -.23, .5, -.04, .013)


@prop("Shelf_Books", F, hull="box")
def _(m):
    """Archive case: three pigeonhole rows stacked with bound registers and scrolls."""
    shelving(m, 1.3, .4, 1.94, (.18, .62, 1.06, 1.5, 1.9), DARK, back=True)
    for z in (.18, .62, 1.06, 1.5):
        for x in (-.22, .22):
            m.box((x, .01, z + .2), (.016, .34, .38), DARK, 0, .002, IN)
        for c in (-.42, 0, .42):
            if m.rng.random() < .62:
                zz = z
                for _k in range(m.rng.randint(3, 7)):
                    t = m.rng.uniform(.022, .045)
                    book(m, (c + m.rng.uniform(-.02, .02), -.03, zz), .26, .24, t, m.rng.choice((INDIGO, INDIGO, PLAIN, OCHRE)), 90 + m.rng.uniform(-6, 6))
                    zz += t
            else:
                for k in range(m.rng.randint(4, 7)):
                    row = k // 4
                    scroll(m, (c - .12 + .075 * (k % 4) + .035 * row, -.02, z + .036 + row * .062), .3, .032, PLAIN, 90, tie=m.rng.choice((None, INDIGO, OCHRE)))
    m.tops = m.tops[-1:]


@prop("Rack_Pigeon", F, hull="box")
def _(m):
    """Letter rack: 5 x 4 holes with bundles waiting for the next rider."""
    w, d, h = 1.2, .32, 1.7
    four_legs(m, w, d, 0, .74, .05, 0, 0, DARK)
    for z in np.linspace(.74, h, 5):
        m.box((0, 0, z), (w, d, .02), WORN, 0, .003, HAND)
    for x in np.linspace(-w / 2 + .01, w / 2 - .01, 6):
        m.box((x, 0, (.74 + h) / 2), (.018, d, h - .74), WORN, 0, .002, IN)
    m.box((0, d / 2 - .006, (.74 + h) / 2), (w, .01, h - .74), DARK, 0, 0, IN)
    for i in range(5):
        for k in range(4):
            q = m.rng.random()
            c = (-w / 2 + .12 + i * .236 + .005, -.03, .752 + k * .24)
            if q < .45:
                leaves_of_paper(m, c, .15, .22, m.rng.randint(3, 9), fan=5)
                m.box((c[0], c[1] - .02, c[2] + .012), (.018, .225, .028), OCHRE, m.rng.uniform(-4, 4), 0, IN)
            elif q < .7:
                for s in range(m.rng.randint(1, 3)):
                    scroll(m, (c[0] - .05 + s * .055, -.02, c[2] + .024), .24, .022, PLAIN, 90, knobs=False, tie=CINNABAR if s == 0 else None)
    m.top(-.5, -.12, .5, .12, h + .01)


@prop("Cabinet_Medicine", F, hull="box")
def _(m):
    """Seventy small drawers, a worn row at hand height and one left open."""
    w, d, h = 1.68, .42, 1.92
    m.box((0, .02, h / 2 + .06), (w - .04, d - .06, h - .16), DARK, 0, 0, IN)
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg(m, sx * (w / 2 - .025), sy * (d / 2 - .025), 0, h - .02, .05, mat=DARK)
    m.box((0, 0, h), (w + .06, d + .06, .045), DARK, 0, .012, IN)
    for i in range(9):
        for k in range(7):
            x, z = -w / 2 + .13 + i * (w - .26) / 8, .24 + k * .236
            hand = math.exp(-((z - 1.1) / .3) ** 2)
            out = .13 if (i, k) == (6, 4) else m.rng.uniform(0, .008)
            m.box((x, -d / 2 + .012 - out, z), (.162, .022, .212), WORN, 0, .005, (.1 + .3 * hand, .2 + .6 * hand, 0, 1))
            if out > .05:
                for s in (-1, 1):
                    m.box((x + s * .072, -d / 2 + .02 - out / 2, z - .01), (.01, out, .17), PALE, 0, 0, IN)
                m.box((x, -d / 2 + .02 - out / 2, z + .03), (.13, out, .02), "Food_Mixed", 0, 0, IN)
            m.box((x, -d / 2 - out, z + .05), (.085, .003, .048), PLAIN, 0, 0, IN)
            torus(m, (x, -d / 2 - .006 - out, z - .045), .014, .0028, BRONZE, axis="y", n=8, k=4)
    m.top(-.76, -.16, .76, .16, h + .023)


@prop("Washstand", F, hull="box")
def _(m):
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        leg(m, .19 * math.cos(a), .19 * math.sin(a), 0, .72 if i in (2, 3) else 1.36, .034, mat=DARK)
    for z in (.2, .66):
        for i in range(4):
            a, b = math.pi / 4 + math.pi / 2 * i, math.pi / 4 + math.pi / 2 * (i + 1)
            m.beam((.19 * math.cos(a), .19 * math.sin(a), z), (.19 * math.cos(b), .19 * math.sin(b), z), .02, .028, DARK, .003, IN)
    m.beam((-.19, .135, 1.35), (.19, .135, 1.35), .026, .03, DARK, .005, HAND)
    pot(m, [(.1, .68), (.17, .71), (.2, .77), (.215, .785)], mat=BRONZE, t=.004, n=20)
    disc(m, (0, 0, .755), .18, "Water")
    hang(m, .24, .4, FLAX, z=1.37, y=.115, folds=3, amp=.012)


# -- screens -----------------------------------------------------------------------------------------------------------
@prop("Screen_Folding", F, hull=[((0, 0, .85), (1.9, .3, 1.7))])
def _(m):
    x, y = -.94, .1
    for i in range(4):
        ang = 22 if i % 2 == 0 else -22
        r = rot_z(-ang)
        w = .5
        c = np.array([x, y, 0]) + r @ np.array([w / 2, 0, 0])
        for s in (-1, 1):
            m.box(c + r @ np.array([s * (w / 2 - .018), 0, .87]), (.036, .026, 1.74), LACQ, r, .004, IN)
        for z in (.09, .52, 1.72):
            m.box(c + (0, 0, z), (w - .07, .026, .04), LACQ, r, .004, IN)
        m.box(c + (0, 0, 1.12), (w - .06, .006, 1.17), "Paper_Window", r, 0, (.12, .1, 0, 1))
        m.box(c + (0, 0, .305), (w - .06, .012, .4), WORN, r, .004, IN)
        for k in range(1, 5):                                  # brushed reeds
            a = c + r @ np.array([-.18 + .07 * k, -.0045, .56])
            b = c + r @ np.array([-.14 + .085 * k, -.0045, 1.0 + .13 * ((k * 7 + i * 3) % 4)])
            m.beam(a, b, .008, .001, INK, 0, IN, up=r @ np.array([0, 1.0, 0]))
        x, y = (np.array([x, y, 0]) + r @ np.array([w, 0, 0]))[:2]


@prop("Screen_Standing", F, hull="box")
def _(m):
    frame(m, (0, .16), 1.5, 1.5, .06, .045, LACQ)
    m.box((0, 0, .92), (1.4, .012, 1.4), "Paper_Window", 0, 0, IN)
    lattice(m, (0, .2), 1.4, 1.42, 6, 6, .014, .022, LACQ)
    for s in (-1, 1):
        m.box((s * .62, 0, .06), (.09, .5, .12), LACQ, 0, .02, IN)
        for y in (-1, 1):
            m.sweep([(-.015, -.02), (.015, -.02), (.015, .02), (-.015, .02)], smooth([(s * .62, y * .2, .11), (s * .62, y * .08, .2), (s * .62, y * .03, .42)], 3), LACQ, color=IN)


@prop("Screen_Net", F, hull="box")
def _(m):
    """Den partition: a net thrown over a rough frame, sewn with floats."""
    for x in (-.95, .95):
        m.beam((x, 0, 0), (x, 0, 2.0), .06, .06, WORN, .006, IN, up=(0, 1, 0))
        m.beam((x, -.28, .03), (x, .28, .03), .06, .06, WORN, .006, IN)
    m.beam((-1.05, 0, 1.96), (1.05, 0, 1.96), .06, .05, WORN, .006, IN)
    n, h = 16, 14
    P = [[(-.92 + 1.84 * (i + .5 * (k % 2)) / n, -.02 - .05 * math.sin(math.pi * k / h) * (1 + .4 * math.sin(i)), 1.94 - 1.72 * k / h) for i in range(n + 1)] for k in range(h + 1)]
    for k in range(h):
        for i in range(n):
            for j in ((i, i + 1) if k % 2 else (i - 1, i)):
                if 0 <= j <= n:
                    m.cylinder(P[k][i], P[k + 1][j], .0035, .0035, 3, ROPE, caps=False, color=(.4, .2, 0, 1))
    for i in range(0, 9):
        m.cylinder((-.85 + i * .21, -.05, 1.93), (-.76 + i * .21, -.05, 1.93), .024, .02, 7, WORN, color=HAND)
    hang(m, .8, 1.3, SAIL, z=1.98, y=-.05, x=.42, folds=3, amp=.03)


# -- lamps and heat ------------------------------------------------------------------------------------------------------
@prop("Lamp_Floor", F, hull="box", light=(0, 0, 1.28))
def _(m):
    for a in (0, 90):
        m.box((0, 0, .03), (.4, .05, .06), DARK, a, .01, IN)
    m.beam((0, 0, .05), (0, 0, 1.1), .036, .036, DARK, .006, HAND, up=(0, 1, 0))
    m.box((0, 0, 1.11), (.26, .26, .02), DARK, 0, .005, IN)
    for x in (-.11, .11):
        for y in (-.11, .11):
            m.beam((x, y, 1.12), (x, y, 1.46), .012, .012, DARK, 0, IN, up=(0, 1, 0))
    m.box((0, 0, 1.29), (.21, .21, .32), "Paper_Lantern", 0, 0, IN)
    for z in (1.13, 1.45):
        for s in (-1, 1):
            m.beam((-.115, s * .11, z), (.115, s * .11, z), .014, .014, DARK, 0, IN)
            m.beam((s * .11, -.115, z), (s * .11, .115, z), .014, .014, DARK, 0, IN)


@prop("Lamp_Oil", F, light=(0, 0, .16))
def _(m):
    """Clay dish lamp on a stand. The wick lies up the inside of the lip and burns there, over the oil."""
    pot(m, [(.05, 0), (.055, .012), (.02, .03), (.018, .09), (.05, .1), (.06, .118)], mat=BROWN, t=.004, n=14)
    disc(m, (0, 0, .112), .052, INK)
    cord(m, [(-.012, 0, .114), (.018, 0, .116), (.042, 0, .123)], .003, FLAX)
    m.lathe([(.001, .0), (.007, .01), (.004, .026), (.001, .04)], (.042, 0, .122), "Ember", 6)


@prop("Candle_Stand", F, hull="box", light=(0, 0, 1.22))
def _(m):
    m.lathe([(.12, 0), (.125, .02), (.05, .05), (.018, .09), (.014, .5), (.024, .54), (.014, .58), (.012, 1.0), (.05, 1.03), (.055, 1.045), (.001, 1.045)], (0, 0, 0), IRON, 12, IN)
    m.cylinder((0, 0, 1.045), (0, 0, 1.18), .016, .014, 9, CINNABAR, color=IN)
    m.lathe([(.001, .0), (.008, .012), (.004, .03), (.001, .045)], (0, 0, 1.183), "Ember", 6)


@prop("Candle", F, light=(0, 0, .2))
def _(m):
    m.lathe([(.05, 0), (.055, .012), (.02, .022), (.018, .05), (.045, .06), (.001, .06)], (0, 0, 0), BRONZE, 12, IN)
    m.cylinder((0, 0, .06), (0, 0, .16), .014, .012, 8, CINNABAR, color=IN)
    m.lathe([(.001, .0), (.007, .01), (.004, .026), (.001, .04)], (0, 0, .163), "Ember", 6)


@prop("Brazier", F, hull="box", light=(0, 0, .5))
def _(m):
    """Iron fire bowl on three legs, coals banked with ash."""
    pot(m, [(.08, .22), (.2, .26), (.28, .35), (.3, .43), (.315, .44)], mat=IRON, t=.012, n=18, col=(.7, .1, 0, 1))
    disc(m, (0, 0, .39), .27, INK, dome=.02, rough=.02)
    for i in range(14):
        a, r = m.rng.random() * 6.28, .19 * math.sqrt(m.rng.random())
        blob(m, (r * math.cos(a), r * math.sin(a), .415), .034, "Ember" if m.rng.random() < .4 else INK, 5, squash=.7)
    for i in range(3):
        a = 2 * math.pi * i / 3 + .5
        m.sweep([(-.016, -.01), (.016, -.01), (.016, .01), (-.016, .01)], smooth([(.33 * math.cos(a), .33 * math.sin(a), 0), (.25 * math.cos(a), .25 * math.sin(a), .13), (.29 * math.cos(a), .29 * math.sin(a), .38)], 3), IRON, color=IN, up=(math.cos(a), math.sin(a), 0))


# -- pegs, racks -------------------------------------------------------------------------------------------------------
def _sleeve(m, s, x, y, z, w, sleeve, ph, mat, lining):
    """One sleeve of a hanging robe, s -1 or 1, bent at the elbow and lined at the cuff. ph: phase of the coat's folds."""
    n, rows, tube = 14, 11, []
    fwd = .030 if s > 0 else .012                                  # one sleeve swings a little forward
    path = smooth([(x + s * w * .11, y - .020, z - .13), (x + s * w * .24, y - .030, z - .27), (x + s * w * .335, y - .030 - fwd * .4, z - .30 - sleeve * .45),
                   (x + s * w * (.33 if s > 0 else .37), y - .024 - fwd, z - .26 - sleeve)], 7)
    path = path[np.linspace(0, len(path) - 1, rows).astype(int)]
    for i, p in enumerate(path):
        t = i / (rows - 1)
        wide = .056 + .050 * t
        crease = 1 - .22 * math.exp(-((t - .52) / .10) ** 2)       # the elbow folds
        tube.append([(p[0] + wide * crease * math.cos(a) * (1 + .10 * math.sin(4 * a + ph)), p[1] + (.026 + .014 * t) * math.sin(a) + .012 * math.sin(3 * a + 5 * t + ph) * t, p[2] + .016 * math.sin(2 * a + s) * t) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    tube = np.array(tube)
    tube[..., 1] = np.minimum(tube[..., 1], .002)
    g = [(i * n + k, (i + 1) * n + k, (i + 1) * n + (k + 1) % n, i * n + (k + 1) % n) for i in range(rows - 1) for k in range(n)]
    m.add(tube.reshape(-1, 3), g, mat, color=IN)
    cuff = tube[-1] + (tube[-1].mean(0) - tube[-1]) * .16
    deep_ = tube[-2] + (tube[-2].mean(0) - tube[-2]) * .45      # the lining turns in and stays inside the sleeve
    m.add(np.vstack([tube[-1], cuff, deep_]), [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)] + [(n + k, 2 * n + k, 2 * n + (k + 1) % n, n + (k + 1) % n) for k in range(n)], lining, color=IN)


def robe(m, x, z, mat, w=.62, h=1.05, y=-.07, lining=FLAX, sash=None, sleeve=.5, fine=(18, 48)):
    """Coat hanging from one peg by its collar, as heavy cloth does: the shoulders fall away from the peg, the body drops in a few deep
    folds that open toward the hem, one front laps the other and swings lower, the sleeves hang down beside it with a bend at the elbow."""
    R, C = fine
    ph, lean = m.rng.random() * 6, m.rng.uniform(-.035, .035)
    body = []
    for i in range(R):
        q = 1 - i / (R - 1)                                            # 1 at the hem
        half = w / 2 * (.16 + .36 * min(1, q * 2.6) ** .7 + .22 * q)
        deep = .034 + .030 * min(1, q * 3) + .014 * q
        row = []
        for k in range(C):
            a = 2 * math.pi * k / C
            sx, sy = math.cos(a), math.sin(a)
            fold = math.sin(5 * a + ph + .8 * q) + .5 * math.sin(9 * a - ph + 1.6 * q)
            open_ = .10 + .90 * q ** .8                                # the peg gathers the cloth, the hem lets it go
            lift = .24 * abs(sx) ** 1.3 * max(0, 1 - q * 2.2)
            lap = .035 * q * max(0, -sy) * (1 if sx > .1 else 0)       # the overlapping front hangs a hand lower
            row.append((x + lean * q + half * sx * (1 + .07 * fold * open_), y - .012 + deep * sy * (.45 if sy > 0 else 1) + .036 * fold * open_ * (sy < .2),
                        z - q * h * (.965 if sx < 0 else 1) - lift - lap + .014 * math.sin(3 * a + ph) * q))
        body.append(row)
    body = np.array(body)
    v = body.reshape(-1, 3)
    f = [(i * C + k, i * C + (k + 1) % C, (i + 1) * C + (k + 1) % C, (i + 1) * C + k) for i in range(R - 1) for k in range(C)]
    per = np.arange(C + 1) * (2.4 * w / C)
    uv = [np.array([[per[k], i * h / R], [per[k + 1], i * h / R], [per[k + 1], (i + 1) * h / R], [per[k], (i + 1) * h / R]]) for i in range(R - 1) for k in range(C)]
    m.add(v, f, mat, uvs=uv, color=IN)
    inner = body[:5] + (np.array([x + lean, y, 0]) - body[:5]) * np.array([.05, .18, 0])
    m.add(inner.reshape(-1, 3), [(i * C + (k + 1) % C, i * C + k, (i + 1) * C + k, (i + 1) * C + (k + 1) % C) for i in range(4) for k in range(C)], lining, color=IN)
    m.add(np.vstack([body[0], inner[0]]), [((k + 1) % C, k, C + k, C + (k + 1) % C) for k in range(C)], lining, color=IN)      # the hem has an edge
    for s in (-1, 1):
        _sleeve(m, s, x, y, z, w, sleeve, ph, mat, lining)
    for s in (-1, 1):                                                  # collar bands leave the peg together, lie on the chest and cross
        q = smooth([(x + s * .040, y - .036, z + .004), (x + s * .058, y - .082, z - .12), (x + s * .020 + lean * .3, y - .118, z - .28), (x + lean * .5 + (-.070 if s > 0 else -.040), y - .128, z - .47)], 5)
        m.sweep([(-.024, -.005), (.024, -.005), (.026, .001), (.022, .006), (-.022, .006), (-.026, .001)], q + (0, -.005 * (s > 0), 0), lining, color=IN, up=(0, 1, 0))
    if sash:
        q = smooth([(x + .035, y - .05, z - .01), (x + .080, y - .128, z - .32), (x + .055 + lean * .6, y - .146, z - .66), (x + .070 + lean, y - .140, z - .94)], 6)
        m.sweep([(-.036, -.004), (0, -.009), (.036, -.004), (.036, .003), (-.036, .003)], q, sash, color=IN, up=(0, 1, 0))
        for d in (-.02, .02):
            cord(m, [q[-1] + (d, 0, 0), q[-1] + (d * 1.3, -.004, -.07)], .004, sash, 4)


@prop("Pegs_Robes", F, mount="wall")
def _(m):
    m.beam((-.7, -.012, 0), (.7, -.012, 0), .024, .09, WORN, .006, IN)
    for x in (-.55, -.18, .18, .55):
        m.cylinder((x, -.02, 0), (x, -.11, .025), .012, .015, 7, PALE, color=HAND)
    robe(m, -.38, .02, INDIGO, sash=OCHRE)
    robe(m, .38, .0, FLAX, h=.95, lining=OCHRE)


@prop("Pegs_One", F, mount="wall")
def _(m):
    m.beam((-.28, -.012, 0), (.28, -.012, 0), .024, .08, WORN, .006, IN)
    for x in (-.18, .18):
        m.cylinder((x, -.02, 0), (x, -.11, .025), .012, .015, 7, PALE, color=HAND)
    robe(m, .02, .015, INDIGO, lining=FLAX)


@prop("Pegs_Practice", F, mount="wall")
def _(m):
    """Practice coats: same plain cut, different sashes, one peg empty."""
    m.beam((-1.05, -.012, 0), (1.05, -.012, 0), .024, .09, WORN, .006, IN)
    for i in range(6):
        x = -.9 + i * .36
        m.cylinder((x, -.02, 0), (x, -.11, .025), .012, .015, 7, PALE, color=HAND)
    robe(m, -.9, .01, FLAX, .5, .86, sash=INDIGO, sleeve=.42, fine=(12, 34))
    robe(m, -.18, .01, FLAX, .5, .82, sash=OCHRE, sleeve=.42, fine=(12, 34))
    robe(m, .54, .01, FLAX, .5, .88, sash=INK, sleeve=.42, fine=(12, 34))


@prop("Rack_Clothes", F, hull=[((0, 0, .8), (1.3, .3, 1.6))])
def _(m):
    for s in (-1, 1):
        m.beam((s * .6, 0, .05), (s * .6, 0, 1.6), .04, .04, LACQ, .006, IN, up=(0, 1, 0))
        m.box((s * .6, 0, .04), (.06, .42, .08), LACQ, 0, .014, IN)
    for z in (.3, 1.05, 1.58):
        m.beam((-.7 if z > 1.5 else -.6, 0, z), (.7 if z > 1.5 else .6, 0, z), .03, .036, LACQ, .006, HAND)
    for s, mat in ((-.3, OCHRE), (.28, INDIGO)):
        for y, d in ((-.022, 1.0), (.03, .7)):
            hang(m, .46, d, mat, z=1.605, y=y, x=s, folds=3, amp=.012, rows=6)
        m.grid([[(s - .23 + .46 * k / 6, -.022 + .052 * r / 2, 1.602 + .008 * (r == 1)) for k in range(7)] for r in range(3)], mat, IN, .004)


@prop("Ladder", F, mount="lean", hull="box")
def _(m):
    """Leans on a wall at y=0: feet 0.62 m out."""
    a, b = np.array([0, -.62, 0]), np.array([0, -.03, 2.7])
    for s in (-1, 1):
        m.beam(a + (s * .2, 0, 0), b + (s * .16, 0, 0), .034, .055, WORN, .006, HAND)
    for i in range(1, 9):
        t = i / 9
        p = a + (b - a) * t
        m.cylinder(p + (-.2, 0, 0), p + (.2, 0, 0), .014, .014, 7, PALE if i == 4 else WORN, color=(.2, .8, 0, 1))
    rope(m, [(-.2, -.41, .92), (-.19, -.45, .95), (-.21, -.44, .98), (-.17, -.4, .96)], .008)


@prop("Step_Stool", F, hull="box")
def _(m):
    for i, z in enumerate((.2, .4)):
        planks(m, (0, .1 * (2 * i - 1) + .0, z), (.42, .2, .026), 1, "x", WORN, col=(.4, .8, 0, 1))
    for s in (-1, 1):
        m.box((s * .19, .1, .195), (.024, .18, .38), WORN, 0, .004, IN)
        m.box((s * .19, -.1, .095), (.024, .18, .18), WORN, 0, .004, IN)
    m.top(-.17, .02, .17, .18, .413)


@prop("Hanging_Painting", F, mount="wall")
def _(m):
    """Mountain-and-water hanging scroll, wide mount, weighted roller."""
    m.box((0, -.008, -.62), (.52, .003, 1.24), FLAX, 0, 0, IN)
    m.box((0, -.011, -.56), (.42, .003, .84), PLAIN, 0, 0, IN)
    for z in (0, -1.25):
        m.cylinder((-.3, -.016, z), (.3, -.016, z), .013 if z else .009, None, 8, DARK, color=IN)
    def ridge(pts, z0, mat, k):
        u = smooth([(x, 0, z) for x, z in pts], 4)[:, [0, 2]]
        relief(m, u, [(p[0], z0) for p in u], -.0125 - k * .001, .001, mat)
    ridge([(-.19, -.5), (-.1, -.34), (-.03, -.22), (.03, -.3), (.1, -.46), (.19, -.52)], -.62, "Stone_Ashlar", 0)
    ridge([(-.2, -.72), (-.12, -.62), (0, -.7), (.09, -.58), (.2, -.69)], -.8, INK, 1)
    strip(m, (.05, -.88), (.17, -.86), .012, .003, -.0125, .001, INK)
    m.box((-.15, -.013, -.2), (.03, .002, .04), CINNABAR, 0, 0, IN)
    cord(m, [(-.24, -.012, .0), (0, -.006, .07), (.24, -.012, .0)], .003)


@prop("Hanging_Map", F, mount="wall")
def _(m):
    """The two channels and the island, inked on joined sheets."""
    m.box((0, -.008, -.5), (1.3, .003, .98), PLAIN, 0, 0, IN)
    for z in (0, -1.0):
        m.beam((-.7, -.014, z), (.7, -.014, z), .024, .03, WORN, .004, IN)
    for pts, w in ((((-.6, -.3), (-.3, -.22), (0, -.2), (.25, -.3), (.4, -.45)), .05), (((-.62, -.75), (-.3, -.82), (0, -.76), (.25, -.66), (.4, -.45)), .06), (((.4, -.45), (.52, -.3), (.6, -.12)), .022)):
        u = smooth([(x, 0, z) for x, z in pts], 5)[:, [0, 2]]
        relief(m, u + (0, w / 2), u - (0, w / 2), -.0095, .001, INDIGO)
    for x, z in ((-.1, -.24), (.02, -.72)):
        m.box((x, -.0112, z), (.02, .002, .11), CINNABAR, 0, 0, IN)
    for i in range(26):
        x, z = m.rng.uniform(-.45, .2), m.rng.uniform(-.6, -.36)
        m.box((x, -.0105, z), (.024, .001, .018), INK, m.rng.uniform(-20, 20), 0, IN)
    for i in range(5):
        x = -.5 + i * .2
        relief(m, [(x - .05, -.12), (x, -.06), (x + .05, -.12)], [(x - .05, -.125), (x, -.125), (x + .05, -.125)], -.0095, .001, "Stone_Ashlar")
