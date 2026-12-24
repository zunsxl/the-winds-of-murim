"""Lantern making, sheet forming and the paper press at the bend in the lane."""
from math import cos, pi, sin, tau

from build_shuangjin_details import BRASS, CLAY, DISK, IRON, JADE, LINEN, WOOD

from .atelier import (
    GILT, HANDS, INDIGO, PAPER, PLANK, RED, REED, STRAW, bar, bead, blossom,
    drawer, frame, paper_stack, plinth, stud, whole,
)


def counter(m):
    """Pierced wheels and red crossbars repeat the silhouette of a paper lamp."""
    w, d, h = m.size
    frame(m, 8, GILT)
    y = -d/2+7
    for z in (12, 57, 76.8):
        m.block((0, 0, z), (w-16, d-13, 3.55))
    for x in (-47, 0, 47):
        drawer(m, x, y, 60.34, 45.5, 16.25, GILT)
        for i in HANDS:
            m.block((x+i*21.5, y+1, 15), (2.85, 5, 42.3), WOOD, .43)
        m.hoop((x, y, 36), (20.6, 20.7), 1.77, WOOD, True)
        m.hoop((x, y, 36), (14.5, 18.4), .87, BRASS, True)
        for u in (-7, 0, 7):
            m.block((x+u, y, 17.5), (2.15, 2.3, 37), RED, .35)
        m.block((x, y, 33), (41.2, 4.8, 5.95), RED, .29)
        blossom(m, x, y-2.48, 36, 5.3, BRASS)
        # Open back with compartmented stock behind the pierced fronts.
        for j in range(6):
            m.cord([(x-14+j*5.36, y+6, 18.08), (x-14+j*5.36, 26, 18.08)], 2.6, LINEN, 16)
            m.cord([(x-14+j*5.36, 24, 18.08), (x-14+j*5.36, 27, 18.08)], 2.8, CLAY, 16)
    for side in HANDS:
        m.block((side*(w/2-7), 0, 16), (3.5, d-15, 64))
        m.block((side*23.5, 0, 15), (2.7, d-17, 62))
    whole(m)


def _casing(m, x, y, z, width, height, shades, profile, ribs, solid=True):
    """Laminated ribs over paper. A bare cage uses the same mandrel."""
    def on(theta, u, v):
        return (x+u*width*.5*cos(theta), y+u*width*.5*sin(theta), z+height*v)

    for i in range(ribs):
        start, end = tau*i/ribs, tau*(i+1)/ribs
        if solid:
            # A separate skin between each successive pair of ribs.
            rings = [[on(start, u*.92, v), on(start, u, v),
                      on(end, u, v), on(end, u*.92, v)] for u, v in profile]
            m.loft(rings, shades[i % len(shades)])
        m.cord([on(start, u, v) for u, v in profile], width*.015, WOOD, 7)
    for u, v in (profile[0], profile[-1]):
        m.spin((x, y, z+v*height-height*.036), (width*u+2.1, width*u+2.1, height*.072),
               DISK, WOOD, ribs)
        m.spin((x, y, z+v*height-height*.011), (width*u+2.55, width*u+2.55, height*.022),
               DISK, BRASS, ribs)


def festival(m):
    """An octagonal red shade clasped by overlapping green lotus petals."""
    w, d, h = m.size
    for z, radius, stock, height in ((0, 20, WOOD, 4), (3.7, 17, BRASS, 1.85),
                                      (5.35, 12, WOOD, 5), (10, 14, 6, 3)):
        m.spin((0, 0, z), (radius*2, radius*2, height), DISK, stock, 16)
    _casing(m, 0, 0, 13, 40, 47, (7, 11), ((.56, 0), (.92, .15), (1, .37),
             (1, .7), (.84, .91), (.54, 1)), 8)
    for i in range(12):
        a = tau*(i+.5)/12
        petals = []
        for r, b, t, z in ((11, 1.5, .9, 9), (16.2, 3.7, 1.4, 12), (19, 5.4, 1.9, 15.5),
                           (20, 4.9, 1.4, 19), (21, 2.7, 1.1, 21.6), (22, .3, .42, 24)):
            petals.append([((r+u*t)*cos(a)-v*b*sin(a), (r+u*t)*sin(a)+v*b*cos(a), z)
                           for u, v in ((-1, 0), (0, -1), (1, 0), (0, 1))])
        m.loft(petals, JADE if i%2 else 6)
    m.spin((0, 0, 61), (12, 12, 3.5), DISK, BRASS, 16)
    m.hoop((0, 0, 67), (5.7, 4.1), .83, WOOD, True)
    m.hulls.extend([((0, 0, 0), (37, 37, 13)), ((0, 0, 13), (39, 39, 47)),
                    ((0, 0, 60), (18, 18, 5))])


def jig(m):
    """A stopped spindle keeps the two collars parallel while the ribs are bent."""
    w, d, h = m.size
    m.block((0, 0, 0), (w, d, 3.5), WOOD)
    for hand in HANDS:
        m.block((0, hand*19.4, 3.4), (w-1, 3.5, 2.6), PLANK)
    x = -14
    m.spin((x, 0, 3.4), (33, 33, 4.2), DISK, WOOD, 24)
    m.spin((x, 0, 7.4), (5.4, 5.4, 39), DISK, REED, 14)
    _casing(m, x, 0, 8.4, 37, 34, (), ((.51, 0), (.78, .1), (.96, .25), (1, .46),
            (.98, .61), (.87, .79), (.66, .93), (.49, 1)), 14, False)
    for z, rad in ((17, 17.65), (34.8, 16.3), (38.8, 13.6)):
        m.hoop((x, 0, z), (rad, rad), .55, STRAW)
    m.cord([(x-6, 0, 45.8), (x+6, 0, 45.8)], 1.27, IRON)
    for i in range(8):
        # Hold-downs are pegged through the base. Strips extend past
        # each stop and have a little natural spring at the ends.
        u = 9+i*2.8
        m.cord([(u, j, 4.25+.006*j*j) for j in (-17, -12, -6, 0, 6, 12, 17)], .83, REED)
    for j in (-11, 11):
        m.block((19, j, 5.25), (27, 3, 2.62), WOOD, .28)
        for u in (6.4, 31):
            m.spin((u, j, 3.4), (1.97, 1.97, 5.2), DISK, BRASS, 10)
    m.hulls.extend([((0, 0, 0), (w, d, 8)), ((x, 0, 8), (36, 36, 37))])


def rack(m):
    w, d, h = m.size
    plinth(m, 4, w, d)
    for hand in HANDS:
        x = hand*81
        m.block((x, 0, 0), (12, d-1, 6))
        m.block((x, 0, 7), (8, 8, 182))
        for side in HANDS:
            # A reverse bracket ties the rail to the transverse foot.
            bar(m, (x, side*25, 7), (x, 0, 45), 5.5, 5, WOOD, (1, 0, 0))
        bar(m, (x, 0, 147), (x-hand*22, 0, 185), 4, 5)
        for z in (16, 47, 161, 181):
            m.block((x, 0, z), (9.45, 9.45, 2.85), BRASS, .29)
    m.block((0, 0, 181), (w-1, 11, 9), WOOD)
    m.block((0, -5.5, 182.5), (w-12, .69, 6), 12, .12)
    m.block((0, 0, 189.5), (w, 15, 4.5), WOOD)
    # A round, a flared and a drum shade show the different rib sets.
    for x, z, width, height, shades, profile, ribs in (
        (-51, 99, 44, 50, (7, 11), ((.41, 0), (.78, .14), (1, .4), (.97, .65), (.81, .87), (.42, 1)), 12),
        (0, 81, 48, 78, (5, 9), ((.82, 0), (1, .14), (.76, .83), (.48, 1)), 8),
        (51, 91, 43, 62, (4, 10), ((.57, 0), (1, .13), (1, .87), (.57, 1)), 10),
    ):
        m.cord([(x, 0, z-22), (x, 0, 184)], .93, BRASS, 10)
        for level in (z+height+6, z-6):
            bead(m, (x, 0, level-2.6), 2.6)
        _casing(m, x, 0, z, width, height, shades, profile, ribs)
        m.spin((x, 0, z-39), (8.2, 8.2, 25), ((.96, 0), (1, .12), (.61, .86), (.28, 1)), shades[0], 16)
        m.spin((x, 0, z-20), (6.4, 6.4, 2.4), DISK, BRASS, 14)
    m.hulls.extend([((0, 0, 0), (w, d, 12)), ((0, 0, 12), (w, 42, h-12))])


def drying(m):
    """Vary the lengths and the curl of the newly lifted leaves."""
    w, d, h = m.size
    for hand in HANDS:
        x = hand*(w/2-9)
        m.block((x, 0, 0), (15, d, 5))
        m.block((x, 0, 4.8), (6, 6, h-10))
        for side in HANDS:
            bar(m, (x, side*17, 4), (x, 0, 29), 3, 3, PLANK, (1, 0, 0))
        m.block((x, 0, h-7), (8, 10, 7), WOOD)
        m.block((x, 0, h-5), (9, 11, 1.8), BRASS)
    m.block((0, 0, 12), (w-14, 5, 7), WOOD)
    for level in (85, 168):
        m.cord([(-w/2, 0, level), (w/2, 0, level)], 2.53, REED, 14)
        for j, x in enumerate((-40, 0, 40)):
            # Each centre section follows its own bowed line down to the lip.
            length = (59, 65, 58)[(j+level) % 3]
            width = 33-j
            rings = []
            for i in range(19):
                t = i/18
                y = -3.27-(2+.9*j)*t**7+.65*sin(9*t)*t
                z = level-length*(1-t)
                ring = []
                for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    curl = .75*u*sin(1.3+2.1*j)*(1-t)**4
                    ring.append((x+u*width/2, y+v*.29+curl, z+.72*u*(1-t)))
                rings.append(ring)
            m.loft(rings, PAPER if (j+level)%3 else LINEN)
            for off in (-10, 10):
                m.block((x+off, -3.4, level-5), (3, 6.2, 11), WOOD, .42)
                stud(m, x+off, -6.54, level+1.7, .82)
    m.hulls.extend([((0, 0, 0), (w-3, d, 21)), ((0, 0, 20), (w, 14, h-20))])


def press(m):
    """Two uprights, a hand-turned screw and a stack of interleaved felts."""
    w, d, h = m.size
    for s in HANDS:
        x = 49*s
        m.block((x, 0, 0), (18, d, 9))
        m.block((x, 0, 7), (12, 12, 127), WOOD, .94)
        for side in HANDS:
            bar(m, (x, side*24, 8), (x, 0, 47), 7, 7, WOOD, (1, 0, 0))
        for z in (11, 53, 103):
            m.block((x, 0, z), (13.7, 13.9, 4), IRON)
    for z in (23, 112):
        m.block((0, 0, z), (w, 17, 14), WOOD, .73)
        for x in HANDS:
            for dx in (-4, 4):
                stud(m, x*49+dx, -8.84, z+6, 1.38)
            m.block((x*58.5, 0, z-.3), (5, 18, 14.6), IRON, .43)
    m.block((0, 0, 36), (106, 53, 9), WOOD)
    for i in range(12):
        m.block((.69*cos(i), 0, 44.91+i*1.5), (73-i%2, 45, 1.52),
                LINEN if i%2 else INDIGO, .2)
    m.block((0, 0, 62.85), (79, 48, 6), PLANK)
    for x in (-28, 28):
        m.block((x, 0, 68.72), (11, 52, 7), WOOD)
    m.block((0, 0, 75.6), (76, 23, 8), WOOD)
    m.spin((0, 0, 83.42), (31, 21, 4), DISK, IRON, 20)
    m.spin((0, 0, 87), (12, 12, 61), DISK, WOOD, 20)
    # Turn a continuous spiral into both exposed lengths of the screw.
    for z, turns in ((87, 6), (125, 5)):
        spiral = [(6*cos(i*pi/10), 6*sin(i*pi/10), z+i*.21) for i in range(turns*20+1)]
        m.cord(spiral, 1.3, REED, 8)
    m.spin((0, 0, 144), (19, 19, 16), DISK, WOOD, 20)
    m.spin((0, 0, 159), (16, 16, 5), DISK, BRASS, 20)
    for hand in HANDS:
        m.cord([(0, 0, 152), (hand*43, hand*17, 152)], 2.86, WOOD, 16)
        m.cord([(hand*39, hand*15.4, 152), (hand*43, hand*17, 152)], 3.62, IRON, 16)
    # Rear cheek carries an open holder for fresh felts.
    m.block((0, 18, 8), (76, 24, 6), WOOD)
    m.block((0, 8.5, 14), (76, 4, 9.8))
    paper_stack(m, 0, 19, 13.96, 54, 16.4, 6.71)
    m.hulls.extend([((0, 0, 0), (110, d, 46)), ((0, 0, 46), (112, 44, 80)),
                    ((0, 0, 126), (93, 28, 35))])


def vat(m):
    """Staved soaking vat with a deckle tipped up against its back lip."""
    w, d, h = m.size
    for s in HANDS:
        m.block((s*48, 0, 0), (13, d, 9))
    m.block((0, 0, 8.9), (w-4, d-5, 6))
    for hand in HANDS:
        for i in range(13):
            m.block(((i-6)*8.6, hand*27, 13.4), (8.55, 5, 28+i%3*.34), PLANK, .37)
        for i in range(5):
            m.block((hand*53, (i-2)*9.76, 13.4), (5, 9.72, 28), WOOD)
        for z in (16, 34):
            m.block((0, hand*29.8, z), (w-4, 1.3, 3.1), IRON)
            m.block((hand*56, 0, z), (1.3, 60, 3.1), IRON)
            for x in (-48, -37, -18, 0, 18, 37, 48):
                stud(m, x, hand*30.34, z+1.5, .89)
    m.block((0, 0, 28), (102, 50, 8.2), LINEN)
    for x in (-41, 41):
        bar(m, (x, -12, 34), (x, 22, 77), 4.2, 3.8, WOOD, (1, 0, 0))
    for i in range(17):
        y = -9+i*1.79
        z = 34+(y+12)*43/34
        m.cord([(-41, y, z), (41, y, z)], .9, REED, 8)
    for y in (-11, 21):
        z = 34+(y+12)*43/34
        m.block((0, y, z-2), (94, 4.7, 4.8), WOOD)
    for x in (0, -24, 24):
        m.cord([(x, -11.6, 36), (x, 20.42, 76.49)], 1.29, REED, 10)
    m.hulls.extend([((0, 0, 0), (w-4, d, 42)), ((0, 7, 42), (92, 27, 34))])


def bundle(m):
    m.block((0, 0, 0), (64, 39, 2.4), WOOD)
    paper_stack(m, 0, 0, 2.34, 60, 35, 9.2)
    paper_stack(m, -7, .3, 11.56, 43, 31, 7.9)
    for x in (-21, 6):
        m.cord([(x, -17.9, 2), (x, -17.2, 16), (x, -15, 19.44), (x, 14.8, 19.44),
                (x, 17.3, 16), (x, 17.7, 2)], .67, STRAW)
        m.hoop((x-1.4, 3, 19.99), (2.7, 1.8), .47, STRAW)
    m.cord([(x, y, z) for x, y, z in ((-14, 9, 20.37), (-12, 4, 20.41),
            (-5, -4, 20.4), (-3, -9, 20.4))], 1.34, JADE, 12)
    stud(m, -1, -19.36, 1.24, .89)
    whole(m)


PIECES = {1: counter, 2: festival, 3: jig, 4: rack, 15: drying, 16: press, 17: vat, 18: bundle}
