"""Fruit on sticks, shaped sweets, folded packets and the wrapping counter.

The open counter faces the lower arcade. On the other side of the court
the same shopware is set up for boxing and dispatch, beside the press.
"""
from math import cos, pi, sin, tau

from build_shuangjin_details import BRASS, CLAY, DISK, IRON, JADE, LINEN, WOOD

from .atelier import HANDS, INDIGO, PAPER, PLANK, REED, STRAW, drawer, frame, plinth, stud, whole
from .court_kitchen import _tray

CREAM, BERRY, LEAF = 4, 5, 6


def skewers(m):
    """Two ranks of sugared hawthorn and golden fruit set into a bound reed core."""
    w, d, h = m.size
    plinth(m, 0, w*.76, d, h=4.2)
    m.spin((0, 0, 4), (39, 33, 27),
           ((.79, 0), (.92, .07), (1, .14), (.77, .37), (.86, .8),
            (.96, .85), (.97, .98), (.94, 1)), INDIGO, 24)
    for z, a, b in ((7.5, 19, 16), (12, 16.3, 13.84), (26.5, 17.6, 15), (30, 18.4, 15.63)):
        m.hoop((0, 0, z), (a, b), .91, BRASS)
    m.spin((0, 0, 30.74), (30.94, 26.6, 7.38),
           ((1, 0), (.96, .43), (.73, .8), (.4, 1)), REED, 32, .087)
    # Each stick goes through the core. Stagger the two lines of fruit.
    for rank, count in enumerate((7, 6)):
        for i in range(count):
            u = i-(count-1)*.5
            y = (rank-.5)*10
            origin = (u*3.5, y, 29.74)
            tilt = u*.172
            length = (42 if not rank else 52)-abs(u)*1.74

            def point(t):
                return (origin[0]+sin(tilt)*t, y+(rank-.5)*t*.097, origin[2]+cos(tilt)*t)

            m.cord([origin, point(length)], .59, STRAW, 7)
            flavour = (BERRY, CLAY, BERRY, 7)[(i+2*rank)%4]
            for j in range(5):
                tx, ty, tz = point(length-3.94-j*5.59)
                m.spin((tx, ty, tz-2.94), (6.13, 6.21, 5.94),
                       ((.35, 0), (.85, .16), (1, .49), (.9, .78), (.52, .98), (.32, .94)),
                       flavour if j != 3 else 9, 10)
                # Broken sliver of pale glaze on the light-facing side.
                m.cord([(tx-.76, ty-2.74, tz-.24), (tx-1.36, ty-2.49, tz+.98)],
                       .31, CREAM, 5)
    m.hulls.extend([((0, 0, 0), (w*.76, d, 5)), ((0, 0, 5), (37, 30, 29)),
                    ((0, 0, 34), (53, 24, 37))])


def _fruit(m, x, y, z, peach, scale=1):
    """Pleated persimmons and a peach with the pinched tip left by the mould."""
    w = 13*scale
    if peach:
        profile = ((.49, 0), (.86, .1), (1, .32), (.96, .53), (.78, .7), (.37, .86), (.16, 1))
        m.spin((x, y, z), (w, w, w*.98), profile, CREAM, 16, .054)
        m.cord([(x, y-w*.451, z+w*.19), (x+.13, y-w*.5, z+w*.4),
                (x+.5, y-w*.41, z+w*.65), (x, y-w*.21, z+w*.84),
                (x, y, z+w*.974)], .4, CLAY)
    else:
        m.spin((x, y, z), (w, w, w*.72),
               ((.55, 0), (.94, .19), (1, .53), (.88, .83), (.58, 1), (.36, .95)), CLAY, 16, .06)
        m.spin((x, y, z+w*.65), (w*.6, w*.6, w*.13), DISK, LEAF, 8)
        m.spin((x, y, z+w*.76), (1.75, 1.75, 2.33), DISK, WOOD, 8)
    for s in HANDS:
        # A narrow folded leaf slips under the sweet.
        m.loft([[(x+s*w*u+du*w*b, y+w*v+dv*w*b*.66, z+w*h)
                 for du, dv in ((1, 0), (0, 1), (-1, 0), (0, -1))]
                for u, v, h, b in ((.22, 0, .04, .18), (.52, -.03, .18, .16),
                                   (.6, .07, .36, .1), (.62, .19, .48, .025))], LEAF if peach else JADE)


def fruits(m):
    _tray(m)
    for i, y in enumerate((-9, 8)):
        z = 3.04
        if i:
            m.block((0, y, 3.1), (66, 16.4, 12.59), WOOD)
            m.block((0, y, 12.4), (68, 16.99, 3.44), INDIGO)
            z = 15.76
        for j in range(4):
            _fruit(m, (j-1.5)*16.45, y, z, (i+j)%2, .945)
    for s in HANDS:
        m.block((s*34, 8, 3.12), (3, 18.24, 15.28), WOOD)
        stud(m, s*34, -1.26, 13.5, .95)
    whole(m)


def _packet(m, x, y, z, w, d, h, paper, cord):
    """Wrap the flat parcels in crossed strips and cinch the ends at a paper tab."""
    m.block((x, y, z), (w, d, h), paper, .92)
    m.block((x, y, z+.79), (w+.32, 1.53, h-.47), cord, .22)
    m.block((x, y, z+.39), (1.77, d+.5, h+.05), cord, .21)
    m.block((x, y-d*.5, z+h*.43), (4.5, 1, 4), BERRY, .26)


def _binding(m, x, y, z, r, finish):
    # The cord follows the sixteen uprights of the basket.
    m.cord([(x+r*cos(j*tau/16), y+r*sin(j*tau/16), z) for j in range(17)], .78, finish, 6)


def _cone(m, x, y, z, height, shade):
    m.spin((x, y, z), (20, 20, height),
           ((.91, 0), (1, .06), (.88, .25), (.43, .81), (.25, .95), (.16, 1)),
           shade, 16, .042)
    for r, f in ((9.32, .17), (7.4, .43), (5.53, .64)):
        _binding(m, x, y, z+height*f, r, BERRY)


def cupboard(m):
    w, d, h = m.size
    frame(m, 7.22)
    for z in (10, 38, 77, 128, 174):
        m.block((0, 0, z), (w-8, d-10, 3.5), WOOD)
        m.block((0, -d*.5+4.72, z+.86), (w-15, 2.67, 1.65), BERRY)
    for s in HANDS:
        m.block((s*59, 0, 10), (4.5, d-14, h-18), WOOD)
        drawer(m, s*28, -21, 13.21, 55.43, 25.1, PLANK)
        for j, u in enumerate((15, 42)):
            for k in range(3):
                _packet(m, s*u, 0, 41.3+k*10.89, 24, 34, 10.95, CREAM if j else PAPER,
                        INDIGO if (j+k)%2 else BERRY)
    m.block((0, 17, 13), (w-16, 3.35, 26), WOOD)
    m.block((0, 0, 176), (w-19, d-15, 12.9), PLANK)
    for i in range(5):
        _cone(m, (i-2)*22, 0, 80.34, 38+(i%3)*3, CREAM if i%2 else 9)
    # Four jars of preserved fruit with cloth collars and fit-over lids.
    for i in range(4):
        x = (i-1.5)*27.36
        m.spin((x, 0, 131.39), (25.22, 26, 33.4),
               ((.67, 0), (.77, .11), (.96, .44), (1, .63), (.86, .78), (.71, .81),
                (.67, .93), (.73, 1)), (JADE, CLAY, JADE, LINEN)[i], 16, .044)
        m.spin((x, 0, 158), (23.2, 23.2, 7.4),
               ((1, 0), (.87, .39), (.75, .53), (.86, .9), (.75, 1)), BERRY, 16, .071)
        _binding(m, x, 0, 161.3, 8.88, STRAW)
        m.spin((x, 0, 165.3), (17.4, 17.4, 2.87), DISK, WOOD, 16)
        m.spin((x, 0, 168), (4.5, 4.5, 2.81), DISK, BRASS, 12)
    whole(m)

def sugar_board(m):
    w, d, _ = m.size
    m.block((0, 0, 0), (w, d, 4.2), WOOD)
    m.block((-12, 2.6, 4), (47.5, 34, 1.9), LINEN, .35)
    # A half-cut slab, broken into sticks nearest the operator.
    for i in range(6):
        x = -29+i*6.2
        m.block((x, 9, 5.74), (6.12, 14.72, 2.5), 7, .34)
        for j in range(4):
            m.spin((x+(j%2-.5)*2, 4+j*3, 8.13), (2.68, 1.49, .65), DISK, CREAM, 7)
        m.block((x-.8, -5.5-.95*(i%3), 5.8), (5.26, 11.78, 2.58), 9, .54)
    # Copper pot with a narrower mouth, syrup surface and wooden grip.
    m.spin((24, 2, 4.04), (28.71, 28, 16.88),
           ((.77, 0), (.88, .22), (.9, .91), (1, .94), (.99, 1),
            (.9, .98), (.83, .93), (.79, .26)), BRASS, 30)
    m.spin((24, 2, 8.27), (23.12, 23, 9.2), DISK, CLAY, 24)
    for i in range(2):
        m.cord([(24+(4+3*i)*cos(j*.22), 2+(3+3*i)*sin(j*.22), 17.45)
                for j in range(21)], .44, BRASS)
    m.cord([(24, -9.8, 16.5), (24, -14.9, 17.88)], 2.1, BRASS, 12)
    m.cord([(24, -14, 17.7), (24, -22.1, 19.7)], 2.57, WOOD, 14)
    m.cord([(26, 0, 12), (18, 18.44, 24.92)], 1.17, REED, 10)
    # A broad scraper left in front of the block.
    m.block((-20, -19.45, 4.03), (24, 7.4, 1.33), IRON, .18)
    m.cord([(-8.5, -19.5, 4.99), (12, -19.5, 6.29)], 1.85, WOOD, 12)
    m.cord([(-9, -19.5, 5.11), (-6, -19.5, 5.27)], 2.09, BRASS, 12)
    m.hulls.extend([((0, 0, 0), (w, d, 8)), ((24, 2, 8), (27, 27, 13))])


def gift(m):
    """A sloped lacquer lid held back by a cord, nine small wells of different sweets."""
    _tray(m)
    for i in range(4):
        m.block((-39+i*14.3, 0, 3.08), (1.6, 41.32, 8.56), BERRY, .23)
        m.block((-17.55, -20+i*13.32, 3.06), (43.04, 1.57, 8.54), BERRY, .23)
    for i in range(3):
        for j in range(3):
            x = -31.85+i*14.3
            y = (j-1)*13.27
            if (i+j)%3==1:
                _fruit(m, x, y, 3, False, .8)
            elif (i+j)%3==0:
                _fruit(m, x, y, 3, True, .8)
            else:
                m.spin((x, y, 3.02), (11, 11, 9.5),
                       ((.76, 0), (1, .17), (1, .79), (.78, 1)), 9, 32, .14)
                m.spin((x, y, 12.35), (5.45, 5.45, .78), DISK, BERRY, 16, .2)
    # The tilted lid rests against the two pegs and the floor of the tray.
    for y in (-16, 16):
        m.block((6.15, y, 3.1), (3.22, 3.35, 14.22), WOOD)

    def top(u, v, height):
        return 12.2+u*.92+height*.392, v, 15.27-u*.392+height*.92

    def panel(u, v, w, d, z, height, tone):
        rings = [[top(u+w*a/2, v+d*b/2, level) for a, b in
                  ((-1, -1), (1, -1), (1, 1), (-1, 1))] for level in (z, z+height)]
        m.loft(rings, tone)

    panel(10, 0, 43, 41, 0, 3.3, WOOD)
    panel(10, 0, 40.3, 38.58, 3, 1.04, BERRY)
    panel(10, 0, 37.3, 35.38, 3.8, .69, PAPER)
    for sign in HANDS:
        panel(10, sign*13, 40, 1.78, 4.31, .65, INDIGO)
        m.cord([top(10+sign*s, v, 4.44+z) for s, v, z in
                ((.85, -1.45, .35), (5.8, -2.81, 2.6), (9, -2.22, 3.5), (10.6, -.9, 3.7),
                 (10.6, 1, 3.7), (9.4, 2.64, 3.25), (6.8, 3.21, 2.25), (.85, 1.45, .38))],
               .87, BERRY)
    panel(10, 0, 2.26, 38, 4.25, 1.09, BERRY)
    panel(10, 0, 4.02, 5.33, 4.91, 1.82, BERRY)
    whole(m)


def _covered_basket(m, x, y, z):
    m.spin((x, y, z), (39, 39, 28), ((.74, 0), (.87, .23), (1, .87), (.99, 1)),
           REED, 24, .043)
    for i in range(16):
        a = i*tau/16
        m.cord([(x+u*cos(a), y+u*sin(a), z+h) for u, h in
                ((14.3, .28), (17, 6.63), (19.42, 24.38), (19.2, 27.6))], .68, STRAW, 6)
    for r, off in ((15.82, 3), (18.83, 18.14), (19.45, 25.64)):
        _binding(m, x, y, z+off, r, PLANK)
    m.spin((x, y, z+27.52), (41, 41, 7.1), ((1, 0), (.99, .49), (.66, .84), (.49, 1)), STRAW, 24)
    m.cord([(x+u, y, z+t) for u, t in ((-8, 34), (-7, 39), (0, 41), (7, 39), (8, 34))], 1.5, WOOD)


def pastry_counter(m):
    w, d, h = m.size
    frame(m, 7.7)
    m.block((0, 0, 11), (w-8, d-9, 3.9), WOOD)
    m.block((0, 0, 68), (w-8, d-9, 3.5), WOOD)
    for x in (-43, 0, 43):
        _covered_basket(m, x, 0, 14.74)
        drawer(m, x, -27, 71.36, 42.4, 15.91, BERRY)
        # A shallow scallop between each pair of brass studs on the rail.
        m.cord([(x+20.6*cos(t*pi/10), -28, 68-8.9*sin(t*pi/10)) for t in range(11)],
               1.84, WOOD, 9)
        for s in HANDS:
            stud(m, x+s*19, -29.6, 65, 1.3)
    for s in HANDS:
        m.block((s*66, 0, 11), (4.5, d-14, 78), WOOD)
    m.block((0, 24, 68), (w-13, 3.2, 19.4), PLANK)
    whole(m)


PIECES = {32: skewers, 33: fruits, 34: cupboard, 35: sugar_board, 36: gift, 37: pastry_counter}
