"""Joinery on the old D3 customs route, viewed from the customer's side.

The six tops keep the clerk's existing hand tools and the plane of the old
counter. The work below them faces -Y. All dimensions are in centimetres.
"""

from math import cos, pi, sin

from build_shuangjin_details import BLUE, BRASS, CLAY, DISK, IRON, JADE, LINEN, WOOD
from . import registry as shop

SIDES = (-1, 1)
RED, CLOUD, KEY, FLOWER = shop.RED, shop.CLOUD, shop.KEY, shop.FLOWER


def _shelf(m, z, face=WOOD):
    m.block((0, -1.7, z-3), (103, 30.4, 3), WOOD, .49)
    m.block((0, -16.94, z-2.92), (97, .83, 2.76), face, .18)


def _drawer(m, x, z, w, h, face=WOOD, *, y=-16.8, ring=True):
    # Solid carcase, recessed front and two narrow rails sitting proud of it.
    m.block((x, y+14.5, z), (w-.7, 24.1, h-.29), WOOD)
    shop._frame(m, x, y, z, w, h, face)
    if ring:
        shop._pull(m, x, y-.57, z+h*.63)
    else:
        shop._peg(m, x, y-.59, z+h*.51, 1.9, BRASS)
        m.cord([(x, y-.74, z+h*.51), (x, y-2.67, z+h*.51)], 1.02, IRON)


def _packet(m, x, y, z, size, cloth, tint):
    """Waxed packet with a folded strap and a six-sided closure."""
    w, d, h = size
    m.block((x, y, z), size, cloth, 2.6)
    for a in SIDES:
        m.block((x+a*w*.29, y, z-.06), (1.62, d+.48, h+.22), tint, .32)
    m.block((x, y-d/2, z+.52*h), (w*.78, .92, 1.28), tint)
    m.cord([(x, y-d/2, z+.55*h), (x, y-d/2-.98, z+.55*h)], 2.71, RED, 6)


def _receipt(m):
    """The left and right ledges hold distinct entries of the same freight bill."""
    shop._end_frames(m)
    _shelf(m, 44, CLOUD)
    _shelf(m, 66, RED)
    m.block((0, -1, 18.04), (3.2, 30, 47), WOOD)
    for sign in SIDES:
        x = 24.7*sign
        _drawer(m, x, 65.87, 47, 14.2, KEY)
        for i in range(2 if sign < 0 else 3):
            shop._folio(m, x+1.53*i, -3-i, 43.92+i*5.61, 32, 22, 5.49, (RED, BLUE, JADE)[i])
        _packet(m, x, -3, 18.03, (38, 24, 18.1), BLUE if sign < 0 else LINEN, BRASS)
    # A brass river crossing both sides of the apron.
    for z in (82, 84.56):
        m.cord([(x, -17.49, z+1.02*sin(pi*x/15)) for x in range(-48, 49, 3)], .53, BRASS, 6)


def _cash(m):
    """Square openings in pierced brass register the three weight classes."""
    shop._end_frames(m)
    _shelf(m, 54, RED)
    for sign in SIDES:
        _drawer(m, sign*24.2, 53.86, 47.85, 25.9, RED)
        for u in (-18, 18):
            shop._peg(m, sign*24.2+u, -17.52, 66.4, 1.12, BRASS)
    for j, x in enumerate((-31, 0, 31)):
        m.block((x, -2, 18), (27, 24, 29), CLOUD)
        shop._peg(m, x, -14.1, 33, 12.6, BRASS)
        shop._peg(m, x, -14.6, 33, 10.8, RED)
        m.hoop((x, -15.1, 33), (9.74, 9.74), .52, BRASS, True)
        m.block((x, -15, 29.4), (7.2, 1.4, 7.2), IRON, .31)
        for sign in SIDES:
            m.block((x+sign*3.9, -15.53, 29), (1, 1.2, 8), BRASS)
            m.block((x, -15.53, 32.5+sign*4), (8.2, 1.2, .91), BRASS)
        for i in range(j+1):
            shop._peg(m, x+4*i-2*j, -17.48, 52.41, .82, BRASS)


def _basket(m, x, y, z, radius):
    h = 20
    m.spin((x, y, z), (radius*2, radius*2, h),
           ((.76, 0), (.81, .05), (.99, .86), (1, .94), (.94, 1)), CLOUD, 18)
    for i in range(5):
        r = radius*(.814+.039*i)
        m.hoop((x, y, z+2.5+3.49*i), (r, r), .62, BRASS if i == 4 else WOOD)
    m.spin((x, y, z+h-.11), (radius*1.85, radius*1.85, 2.88), DISK, KEY, 16)
    m.hoop((x, y, z+h+2.6), (2.3, 2.6), .57, RED, True)


def _tea(m):
    shop._end_frames(m)
    _shelf(m, 49, RED)
    for x in (-30, 0, 30):
        _basket(m, x, -3, 18.03, 12)
    _drawer(m, -31, 48.96, 34.6, 30.8, FLOWER)
    m.block((-12.85, -1, 48.89), (2.2, 29, 32))
    for j, colour in enumerate((JADE, CLAY, LINEN)):
        _packet(m, 16.3+j, -1-1.37*j, 48.98+j*9.28, (48, 23, 9.19), colour, RED)
    for x in (-39, 39):
        shop._ticket(m, x, -17.32, 83.5, 14.8, RED)


def _swatch(m, x, y, z, width, height, cloth, binding, sway):
    """Flat woven length with a slight drape and a doubled hem."""
    rings = []
    for dy, fraction in ((-.14, 0), (-.65, .07), (.37, .32), (.9, .63), (.1, .9), (0, 1)):
        u = x+sway*(1-fraction)
        rings.append([(u+i*width/2, y+dy+j*.66, z+height*fraction)
                      for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    m.loft(rings, cloth)
    for offset in (1.23, 3.47):
        m.block((x+sway, y-1, z+offset), (width-.87, 1.31, 1.29), binding, .19)


def _cloth(m):
    shop._end_frames(m)
    _shelf(m, 52, KEY)
    for row, level in enumerate((47, 77)):
        m.cord([(-51.4, -14, level), (51.4, -14, level)], 1.35, BRASS, 12)
        for i, colour in enumerate((BLUE, LINEN, RED, JADE, CLAY)):
            length = 19.4+(i*5+4*row) % 8
            _swatch(m, (i-2)*18.4, -15, level-length, 16, length,
                    colour if not row else (CLAY, BLUE, FLOWER, RED, LINEN)[i],
                    BRASS if row else IRON, .61*i-1.1)


def _courier(m):
    shop._end_frames(m)
    _shelf(m, 42, RED)
    _shelf(m, 66, KEY)
    for i, x in enumerate((-32, 0, 32)):
        _packet(m, x, -3, 18.07, (28, 23.5, 15+i), (BLUE, LINEN, JADE)[i], RED)
        _drawer(m, x, 65.91, 31.45, 14.1, CLOUD, ring=False)
        for j in range(2+i):
            shop._roll(m, x-3.36*(i+1)+j*6.72, -14, 45.14, 3.31, 25, LINEN, RED)
        shop._ticket(m, x+9, -17.43, 66, 13+i, BLUE)
    for x in (-16, 16):
        m.block((x, -2, 41.91), (2.55, 28, 21.55))
    for x in (-36, -12, 12, 36):
        m.cord([(x+t, -17.44, 85-4.64*cos(t*pi/24)) for t in range(-12, 13, 2)], .78, BRASS)


def _stamps(m):
    shop._end_frames(m)
    _shelf(m, 43, RED)
    _shelf(m, 63, FLOWER)
    for j, z in enumerate((43, 63)):
        for i, x in enumerate((-32, 0, 32)):
            _drawer(m, x, z-.08, 31.48, 16.95, RED if i == 2-j else KEY, ring=False)
            for u in (-9, 9):
                shop._peg(m, x+u, -17.54, z+8.2, .89, BRASS)
    for i in range(2):
        shop._folio(m, -24+i, -3, 18.05+7.15*i, 38, 23, 7, BLUE if i else RED)
    for j in range(5):
        shop._roll(m, 6+j*9.4, -14.62, 22.53, 4.62, 24, LINEN, JADE)


_COUNTERS = {24: _receipt, 25: _cash, 26: _tea, 27: _cloth, 28: _courier, 29: _stamps}


def build(m, number):
    if number in _COUNTERS:
        _COUNTERS[number](m)
    else:
        from .guild_cabinets import CABINETS
        CABINETS[number](m)
