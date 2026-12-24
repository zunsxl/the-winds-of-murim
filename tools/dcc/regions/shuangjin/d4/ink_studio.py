"""The writer's shop, painting room and the upper study."""
from math import cos, pi, sin, tau

from build_shuangjin_details import BLUE, BRASS, CLAY, DISK, INK, IRON, JADE, LINEN, WOOD

from .atelier import (
    GILT, HANDS, INDIGO, PAPER, REED, RED, VINE, bar,
    dish, drawer, frame, jar, plinth, stud, whole,
)


def shop(m):
    """Shallow drawers above a row of paper blocks cut to order."""
    w, d, h = m.size
    frame(m, 8, BRASS)
    for level in (12, 49):
        m.block((0, 0, level), (w-16, d-13, 4))
    for x in (-78, -26, 26, 78):
        m.block((x, 0, 15), (4, d-16, 76))
    for column, x in enumerate((-51.43, 0, 51.43)):
        for i in range(2):
            drawer(m, x, -28.12, 53+i*17.9, 50.8, 17.57, RED if (i+column)%2 else WOOD)
        for i in range(5-column):
            z, u = 15.91+i*6, x+1.26*sin(i*3.8)
            m.block((u, -1, z), (42, 45, 6.1), BLUE if (i+column)%2 else LINEN)
            m.block((u, -23.59, z+.81), (36, .76, 4.43), LINEN, .2)
            m.block((u+(1-2*(i%2))*10, -1.47, z+.11), (2.1, 46.41, 6.03), BRASS, .23)
    # Deep back board and a continuous relief above the drawer pulls.
    m.block((0, 25, 16), (151, 3.5, 74), WOOD)
    m.block((0, -29.71, 88.7), (w-13, 2.15, 4.1), GILT)
    whole(m)


def _brush(m, x, y, z, length, wide, stock=WOOD):
    """Hang a brush tip down. Leave the last centimetre stained with ink."""
    m.spin((x, y, z), (wide, wide, length), ((.12, 0), (.57, .048), (.86, .10),
           (1, .16), (.76, .25)), LINEN, 16)
    m.spin((x, y, z-.12), (wide, wide, length), ((.13, 0), (.63, .048), (.78, .072)), IRON, 16)
    m.spin((x, y, z+.245*length), (wide*.68, wide*.68, .71*length), DISK, stock, 14)
    for level, metal in ((.23, BRASS), (.271, IRON), (.895, BRASS)):
        m.spin((x, y, z+level*length), (wide*.87, wide*.87, .047*length), DISK, metal, 16)
    m.hoop((x, y, z+.967*length), (1.26, .058*length), .34, BRASS, True)


def brushes(m):
    w, d, h = m.size
    plinth(m, 0, w, d)
    m.block((0, 0, 4.51), (44, 25, 4.65), VINE)
    for s in HANDS:
        x = s*20
        m.block((x, 5, 8.4), (4, 4, 45))
        bar(m, (x, 5, 17.4), (x, -10, 8), 2.2, 2.6, WOOD, (1, 0, 0))
        stud(m, x, 2.87, 32, 1.3)
        m.block((x, 5, 50), (6.5, 6.43, 6.2), WOOD)
    m.block((0, 5, 48.4), (w, 5.5, 5.4), WOOD)
    for i, x in enumerate((-13, -6.5, 0, 6.5, 13)):
        length = (30, 26, 34, 28, 32)[i]
        m.cord([(x, -2, 51), (x, 6, 51)], .9, BRASS, 12)
        _brush(m, x, 0, 51-length*.982, length, 4.12-i*.22, RED if i%2 else WOOD)
    for k, x in enumerate((-7, 9)):
        m.block((x, -8, 9.09), (13, 5, 3.81), IRON)
        m.block((x, -8, 12.89), (7-k*2, 2.6, .16), BRASS, .04)
    m.hulls.extend([((0, 0, 0), (w, d, 12)), ((0, 3, 11), (46, 9, 45))])


def album(m):
    """A sewn book opens at a painted view. Two brass weights hold the page."""
    w, d, h = m.size
    m.block((0, 0, 0), (w, d, 1.89), WOOD)
    m.block((-10, 0, 1.84), (54, 35, .89), BLUE)
    for j in range(2):
        for i in range(6):
            x = -23+26*j
            m.block((x, 0, 2.6+i*.49), (25, 33, .55), LINEN, .093)
        m.block((x, 0, 5.52), (24.73, 32.95, .46), INK-j-1, .12)
        # A finished sheet is read standing on the room side (-Y).
        def turn(u, v):
            return (.51+.22*(.5-u)+.22*(.5-j), .74+.444*(v-.5))
        _, _, first, last = m.parts[-1]
        for face in range(first, last):
            points = [m.verts[k] for k in m.faces[face]]
            if min(z for _, _, z in points) > 5.975:
                m.face_uvs[face] = [turn((px-x)/24.73+.5, py/32.95+.5) for px, py, _ in points]
        m.block((x-10+20*j, -2, 5.89), (2.3, 20, 2.07), BRASS, .4)
    m.cord([(-10, -17.1, 3.6), (-10, 17.1, 3.6)], 1.88, LINEN, 10)
    m.spin((27, 4, 1.79), (18, 20, 5.2), DISK, IRON, 22)
    m.spin((27, 3, 6.81), (14, 15, .42), DISK, 5)
    m.block((30, -14, 1.86), (9, 8, 5.7), RED)
    m.block((30, -14, 7.45), (7, 6.4, 1.83), BRASS, .36)
    m.cord([(19, -18, 6.6), (21, 16, 6.6)], 1.23, WOOD, 14)
    m.cord([(21, 15, 6.6), (21.2, 19.6, 6.6)], .91, IRON, 14)
    whole(m)


def _stand(m):
    """Through feet, two standards and a transverse stretcher below the silk."""
    w, d, h = m.size
    reach = w/2-7
    for t in HANDS:
        x = t*reach
        m.block((x, 0, 0), (13, d, 6.9), WOOD)
        m.block((x, 0, 6.5), (6.85, 7, h-10), WOOD)
        m.block((x, 0, 7), (8.2, 8, 4.1), BRASS)
        for s in HANDS:
            bar(m, (x, s*(d/2-6), 6.3), (x, 0, 22), 4.3, 4.3, WOOD, (1, 0, 0))
        m.block((x, 0, h-12), (9.4, 9.4, 12), WOOD)
        stud(m, x, -4.7, h-5, 1.38)
    m.block((0, 0, 19), (w-9, 5.4, 6))
    m.block((0, 0, h-12), (w, 6, 6.8))
    m.hulls.extend([((0, 0, 0), (w-1, d, 23)), ((0, 0, 23), (w, 10, h-23))])


def _leaf(m, start, tip, width, colour):
    # Four-sided curved brush stroke with its foot sunk into the silk.
    x0, z0 = start
    x1, z1 = tip
    v, u = z0-z1, x1-x0
    length = (u*u+v*v)**.5
    rings = []
    for t, w in ((0, .11), (.32, .76), (.57, 1), (.84, .45), (1, .06)):
        x = x0+t*u
        z = z0-t*v+.78*sin(pi*t)
        rings.append([(x+v*width*w*j/length, -1.66+.19*i, z+u*width*w*j/length)
                      for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    m.loft(rings, colour)


def scrolls(m):
    """A sample commission of three bamboo sprays behind the drying table."""
    _stand(m)
    for j in (-1, 0, 1):
        x = j*43
        floor = 33+abs(j)*16
        for z in (floor, 174):
            m.cord([(x-21, 0, z), (x+21, 0, z)], 2.36, WOOD, 14)
            for hand in HANDS:
                m.cord([(x+19*hand, 0, z), (x+21.3*hand, 0, z)], 2.73, BRASS, 14)
        m.block((x, 0, floor), (38, 2.67, 174-floor), 10)
        m.block((x, -1.36, floor+12), (33, .67, 143-floor), 5, .26)
        m.cord([(x-16, 0, 175), (x, 0, 184), (x+16, 0, 175)], .81, BRASS)
        # A different lean and leaf order on each sheet.
        path = [(x+3*j*cos(i*.58)+i*.88-5, -1.77, floor+18+i*(128-floor)/6)
                for i in range(7)]
        m.cord(path, .59, IRON, 7)
        for i in (1, 3, 5):
            u, _, z = path[i]
            hand = 1 if (j+i//2)%2 else -1
            for offset, rise in ((10, 9), (6, 14), (-7, 8), (10, -3)):
                end = max(x-14, min(x+14, u+offset*hand))
                _leaf(m, (u, z), (end, z+rise), 1.47, IRON if rise!=14 else 4)
        m.block((x-10, -1.66, floor+17), (4, .57, 6), 7, .1)


def paints(m):
    """Three trays of seals, two rows of pigment drawers and wrapped blocks."""
    w, d, h = m.size
    plinth(m, 0, w, d, h=9)
    for s in HANDS:
        m.block((s*49, 0, 8.88), (6, 44, 167))
    m.block((0, 20, 8.8), (94, 4.1, 166))
    for z in (56, 97, 134, 172):
        m.block((0, 0, z), (w, d, 5))
    m.block((0, 0, 176.71), (w-5, d-3, 2.29), VINE)
    # Recess the runners so the little gaps between faces stay visible.
    for z in (31.22, 77.58):
        m.block((0, 1.4, z), (94, 34.7, 2.9))
    for i in (-1, 0, 1):
        for j, z in enumerate((8.91, 32.5, 60.77, 78.85)):
            height = 23.31 if j<2 else 17.83
            m.block((i*30.5, .12, z-.1), (29.8, 35.4, height-1.56))
            drawer(m, i*30.5, -20.43, z, 30.2, height, RED if (j+i)%3 else WOOD)
        for j in range(2):
            x = 30.1*i+7*j-4
            m.block((x, 0, 101.96), (6.4, 29, 17+7*j), JADE if not i else CLAY)
            m.block((x, -14.5, 106), (4.6, .5, 8), LINEN)
        for j in range(3-i):
            m.block((i*30, 0, 138.95+j*7.1), (28, 28, 7.12), BLUE if j%2 else LINEN)
            m.block((i*30-5, 0, 139.04+j*7.1), (1.6, 28.8, 7.08), BRASS, .21)
    whole(m)


def easel(m):
    """The central river valley from the city painting sheet on framed silk."""
    w, d, h = m.size
    _stand(m)
    m.block((0, 0, 25), (96, 3.53, 154), 4)
    m.block((0, -1.9, 34), (88, .97, 132), 5, .29)
    m.block((0, -2.43, 44), (83, .87, 112), INK, .21)
    # Crop one view of the valley, without spanning the lower cloth stock.
    _, _, first, last = m.parts[-1]
    for index in range(first, last):
        points = [m.verts[k] for k in m.faces[index]]
        if max(y for _, y, _ in points) < -2.86:
            m.face_uvs[index] = [(.398-.353*x/83, .521+.46*(z-44)/112) for x, y, z in points]
    for x in (-47, 47):
        m.block((x, -2, 23), (4.52, 5.74, 155), WOOD)
        stud(m, x, -5.1, 87, 1.57)
    for z in (24, 174):
        m.block((0, -1.2, z), (105, 5.8, 4.2), WOOD)
    m.block((-34, -2.98, 50), (5.62, .44, 8.74), 7, .11)
    for j in (-1, 1):
        m.block((-34+j*1.38, -3.23, 51.3), (1.45, .14, 5.75), LINEN, .035)


def long_table(m):
    """A low waist and paired stretchers leave room to open a long scroll."""
    w, d, h = m.size
    frame(m, 7.2)
    for side in HANDS:
        y = side*29
        for z in (16, 25):
            m.block((0, y, z), (w-13, 4.2, 3.7))
            m.block((0, y+side*2.1, z+.89), (w-19, .65, 1.9), RED, .14)
        m.block((0, y, 58), (w-13, 4.62, 12.3), WOOD)
        m.block((0, y+side*2.36, 61), (w-22, .54, 6.3), VINE, .21)
        for x in (-73, -64, 64, 73):
            m.block((x, y, 17), (3.2, 4.1, 9.3))
        for end in HANDS:
            bar(m, (end*81, y, 37), (end*59, y, 60), 5, 4)
            stud(m, end*58, y-2.54, 62, 1.43)
    whole(m)


def scroll_jars(m):
    """Rolls of various lengths lean into the rim of the storage jars."""
    w, d, h = m.size
    plinth(m, 0, w, d, h=8.2)
    for j, x in enumerate((-38, 0, 38)):
        jar(m, x, 0, 8.11, 36, 64, (JADE, CLAY, LINEN)[j], False)
        for i in range(4):
            a = tau*i/4+.5
            height = (85, 69, 61, 78)[(2*i+j)%4]+4*sin(i*2+j)
            start = (x+6.4*cos(a), 6.4*sin(a), 43)
            def point(t):
                return x+(6.4+5*t)*cos(a), (6.4+5*t)*sin(a), 43+height*t
            m.cord([start, point(1)], 3.38, (REED, PAPER, INDIGO, LINEN)[(i+j)%4], 16)
            for t in (.45, .78):
                m.cord([point(t), point(t+.027)], 3.7, WOOD, 16)
            m.cord([point(.97), point(1.035)], 3.71, BRASS, 16)
            m.cord([point(1), point(1.123)], 1.71, WOOD, 16)
    m.hulls.extend([((0, 0, 0), (w, d, 64)), ((0, 0, 62), (109, 30, 69))])


def palette(m):
    """Little scallop shells of powdered colour with a pestle and two ink sticks."""
    w, d, _ = m.size
    m.block((0, 0, 0), (w, d, 3), WOOD)
    for x, y, tint in ((-22, -10, CLAY), (-5, -10, JADE),
                                     (11, -10, IRON), (-22, 9, BRASS), (-5, 9, RED)):
        # Fluted lips, flattened on one side for the thumb.
        m.spin((x, y, 2.94), (16, 14, 4.92), ((.51, 0), (.66, .25), (1, .95),
               (.95, 1), (.86, .92), (.51, .32)), LINEN, 32, .11)
        m.spin((x, y, 4.34), (10.4, 10.47, 2.96), ((.85, 0), (1, .35),
               (.61, .83), (.39, 1)), tint, 16)
    dish(m, 14, 9, 2.85, 16, 8.1)
    m.cord([(12, 8, 4.6), (15, 10, 9.2), (21, 13, 16.8)], 2, WOOD, 12)
    for i in range(2):
        m.block((23+5*i, -6, 2.82), (3.63, 23, 3.8), IRON, .43)
        m.block((23+5*i, -11, 6.52), (3.96, 4.22, .5), GILT, .16)
    m.hulls.extend([((0, 0, 0), (w, d, 8.4)), ((15, 10, 7.5), (14, 9, 8.7))])


PIECES = {8: shop, 9: album, 10: brushes, 11: scrolls, 12: paints, 27: easel,
          28: long_table, 29: scroll_jars, 30: palette}
