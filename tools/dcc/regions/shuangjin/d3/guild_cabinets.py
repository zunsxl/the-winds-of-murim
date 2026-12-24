"""Stock facing the customer at the D3 freight, tariff and permit desks."""

from math import cos, pi, sin

from build_shuangjin_details import BLUE, BRASS, CLAY, DISK, IRON, JADE, LINEN, WOOD
from . import broker_counters as counter
from . import registry as shop

SIDES = (-1, 1)
RED, CLOUD, KEY, FLOWER = shop.RED, shop.CLOUD, shop.KEY, shop.FLOWER


def _panel(m, x, level, width, height, face):
    """A framed door with a hung handle and two bronze strap hinges."""
    counter._drawer(m, x, level-.07, width, height, face, y=-20)
    for side in SIDES:
        for z in (level+6, level+height-6):
            m.block((x+side*(width*.5-4.5), -21, z), (7.2, .95, 1.6), BRASS, .14)


def _chest(m, x, y, z, cloth):
    """Wrapped docket chest with a lift-off lid and ribbon below the lock."""
    m.block((x, y, z), (47, 32, 24), WOOD, .74)
    m.block((x, y, z+23.8), (48.5, 33.7, 4), CLOUD)
    for side in SIDES:
        m.block((x+side*15.5, y, z-.02), (3.1, 34.53, 28.22), cloth)
        for level in (3, 24.9):
            shop._peg(m, x+side*15.5, y-17.31, z+level, .92, BRASS)
    m.block((x, y-16, z+15), (7, 2.11, 11.5), IRON)
    shop._ticket(m, x, y-16.88, z+20, 15, cloth)


def _records(m):
    shop._shelf_unit(m, (15, 51, 87, 128))
    for side in SIDES:
        _chest(m, 27*side, -2, 14.94, RED if side < 0 else BLUE)
        _panel(m, 27*side, 51, 53, 32.3, KEY)
    for i, x in enumerate((-42, -15, 12, 39)):
        # Files stand on their fore edges, staggered towards the opening.
        for j in range(3):
            h = 28.3+(3*j+i) % 8
            u = x+8.4*(j-1)
            y = -16.2+(j*4+i*3) % 5
            m.block((u, y+14, 86.96), (7.4, 28, h), (BLUE, CLOUD, RED, JADE)[i])
            m.block((u, y-.1, 89.3), (6.11, .66, h-6), LINEN)
            m.block((u, y-.67, 92+j*2), (7.16, .78, 3.3), BRASS)
            for level in (101, 106, 110):
                m.block((u, y-.56, level), (2.8, .32, .98), IRON, .09)
    for i, x in enumerate((-33, 0, 33)):
        counter._packet(m, x, -3, 127.96, (30, 29, 19+i), (RED, BLUE, LINEN)[i], CLAY)
        counter._packet(m, x-1, -1, 146.89+i, (26, 26, 17), (JADE, RED, BLUE)[i], BRASS)


def _tea_caddy(m, x, z, colour, height):
    m.spin((x, -3, z), (26, 26, height),
           ((.67, 0), (.72, .05), (.81, .11), (.98, .32), (1, .68),
            (.85, .81), (.64, .89), (.64, .94), (.68, .95), (.68, 1)), colour, 16)
    m.spin((x, -3, z+height-.12), (20, 20, 3.5), DISK, WOOD, 16)
    m.spin((x, -3, z+height+3.19), (5, 5, 3.4), DISK, BRASS, 12)
    m.block((x, -15.62, z+.29*height), (7.9, 1.38, .38*height), LINEN, .34)
    shop._peg(m, x, -16.3, z+.41*height, 2.35, RED)


def _balance(m, z):
    m.block((0, -1, z), (32, 24, 5.1), WOOD)
    m.spin((0, -2, z+4.92), (13, 13, 7.6), DISK, BRASS, 12)
    m.cord([(0, -2, z+8), (0, -2, z+61)], 1.64, BRASS, 10)
    m.cord([(-37, -2, z+53), (37, -2, z+57)], 1.22, BRASS, 10)
    shop._peg(m, 0, -3.6, z+55, 3.29, IRON)
    for side in SIDES:
        x = 33*side
        lower = z+20+1.8*side
        upper = z+55+1.8*side
        # All three loops meet the brass lip, above the four sample weights.
        m.spin((x, -2, lower), (30, 30, 5.1),
               ((.39, 0), (.94, .74), (1, 1), (.93, .94), (.43, .24)), BRASS, 20)
        for j in range(3):
            a = 2*j*pi/3
            m.cord([(x+14.25*cos(a), -2+14.25*sin(a), lower+4.53),
                    (x, -2, upper)], .39, IRON, 6)
        for j in range(2):
            m.spin((x+8*j-4, -2, lower+1.1), (6.5, 6.5, 4.6+j), DISK, IRON, 12)


def _tariff(m):
    shop._shelf_unit(m, (15, 54, 102))
    for side in SIDES:
        _panel(m, 27*side, 15, 53, 35.2, RED)
    for x, colour, size in ((-36, JADE, 32), (0, BLUE, 36), (36, CLAY, 30)):
        _tea_caddy(m, x, 53.96, colour, size)
    _balance(m, 101.94)
    for x in (-41, 41):
        shop._ticket(m, x, -21.54, 185.4, 17, RED)


def _tallies(m, centre, z, colour):
    # The writing faces catch a separate flash of colour from the end grain.
    m.block((centre, -3, z), (42, 21, 3.5), CLOUD)
    m.block((centre, -3, z+3.27), (34, 11, 8.2), colour)
    for j in range(-3, 4):
        heel = centre+j*3.72
        top = centre+j*7.15
        high = z+44-1.6*abs(j)
        m.cord([(heel, -3, z+10), (top, -3, high)], 1.7, LINEN, 8)
        m.cord([(top-.12*j, -3, high-1.63), (top+.1*j, -3, high+.9)], 1.84, RED, 8)
        for i in range(2+(j % 2)):
            u = heel+(top-heel)*(high-16-i*4-z)/(high-z-10)
            shop._peg(m, u, -4.57, high-6-i*4, .63, IRON)
    shop._peg(m, centre, -8.46, z+7.5, 3, BRASS)


def _charters(m):
    shop._shelf_unit(m, (15, 56, 96, 126))
    for x in (-36, 0, 36):
        counter._drawer(m, x, 14.94, 35.37, 37.2, CLOUD, y=-20)
    for j, x in enumerate((-32, 0, 32)):
        counter._packet(m, x, -3, 55.95, (28, 28, 25.1), (JADE, BLUE, LINEN)[j], BRASS)
        for k in range(3):
            shop._roll(m, x+9.3*(k-1), -17.2+k*.48, 100.31, 4.53, 31.3, LINEN, RED)
    for side in SIDES:
        _tallies(m, side*27.5, 125.97, RED if side < 0 else BLUE)


def _cloth(m):
    shop._shelf_unit(m, (15, 57, 84))
    for i, x in enumerate((-42, -21, 0, 21, 42)):
        shop._roll(m, x, -16, 24.62, 9.95, 30, (RED, JADE, BLUE, CLAY, LINEN)[i], BRASS)
    for side in SIDES:
        _panel(m, 27*side, 57, 53, 23.14, FLOWER)
    m.cord([(-61, -4.55, 167), (61, -4.55, 167)], 2.21, BRASS, 14)
    for i, cloth in enumerate((BLUE, LINEN, RED, JADE, KEY)):
        x = -42+21*i
        length = (71, 62, 73, 67, 58)[i]
        counter._swatch(m, x, -7, 167-length, 19.68, length, cloth, BRASS, i*.63-1.19)
        for sign in SIDES:
            u = x+sign*6
            m.hoop((u, -6.12, 167.4), (2.24, 3.7), .62, BRASS, True)


def _sort(m):
    shop._shelf_unit(m, (15, 55, 91, 133))
    _chest(m, -26.8, -1.86, 14.91, RED)
    counter._drawer(m, 27, 14.92, 52, 36.2, KEY, y=-20)
    m.block((0, -1, 54.94), (2.7, 36, 33))
    for j, x in enumerate((-27, 27)):
        for i in range(2):
            counter._packet(m, x+i, -4+i, 54.94+i*12.93, (44, 26, 13), (BLUE, CLAY)[j], LINEN)
    for x in (-18, 18):
        m.block((x, -1, 90.94), (3, 37, 89))
    for i, x in enumerate((-36, 0, 36)):
        colour = (RED, JADE, BLUE)[i]
        for j in range(1+i):
            counter._packet(m, x, -4.85+j, 90.95+j*10.95, (29, 27, 11), colour, BRASS)
        counter._packet(m, x, -4.6, 132.94, (28, 28, 22), LINEN, colour)
        shop._ticket(m, x-9, -21.43, 132.74, 17, colour)
        shop._ticket(m, x+8, -21.43, 185.4, 21, colour)


def _passes(m):
    shop._shelf_unit(m, (15, 50, 86, 124))
    for i, x in enumerate((-36, 0, 36)):
        for j, z in enumerate((15, 50)):
            counter._drawer(m, x, z-.09, 35.56, 31.2, RED if (i+j) % 2 else CLOUD, y=-20)
            shop._ticket(m, x-10, -20.62, z+23, 15.21, IRON)
        for j in range(3):
            shop._roll(m, x+10.8*(j-1), -17+j, 91.03, 5.21, 31.5, LINEN, BLUE if i else RED)
    for x in (-18, 18):
        m.block((x, -1, 86), (2.63, 38.2, 35))
    for i, x in enumerate((-30, 0, 30)):
        height = 23+(i*7) % 11
        m.block((x, -2, 123.94), (25, 28, 10.3), KEY)
        m.block((x, -2, 133.98), (15.4, 15.4, height), JADE, 1.48)
        m.block((x, -2, 133.78), (17, 17, 4.3), RED)
        m.hoop((x, -2, 136+height), (5, 6.4), 1.54, BRASS, True)


CABINETS = {30: _records, 31: _tariff, 32: _charters, 33: _cloth, 34: _sort, 35: _passes}
