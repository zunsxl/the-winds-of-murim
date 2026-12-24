"""The hanging boards along the west side of the Lantern Cross.

X runs from the return post to the door. A customer on -Y sees
positive X on their left. Cut both charts from the lettering plate
in reading order, with an independent face on the other side.
"""

from __future__ import annotations

from math import cos, pi, sin


HANDS = (-1, 1)


def _letter(p, index):
    slot, (l, t, r, b) = p.cell(index, 3)
    return slot, (r, t, l, b)


def _print(m, p, mark, z, size, depth):
    for hand in HANDS:
        def face(u, v):
            return hand * size * (.5-u), hand * depth, z + size * (.5-v)
        m.grid(_letter(p, mark), (1, 1), face)


def _ties(m, p, reach, seat):
    h = m.row["spanCm"][2]
    m.turn(p.BRASS, (0, 0), [(h-4, 1.64), (h-3.3, 2.2), (h-1, 2.16), (h, 1.45)], 16)
    for s in HANDS:
        x = s*reach
        m.line(p.CORD, [(x, 0, seat), (x*.81, 0, seat+3.85), (s, 0, h-3.2)], .84)
        m.turn(p.IRON, (x, 0), [(seat-.6, 2.3), (seat+.8, 2.42), (seat+2, 1.5)], 10)


def _roller(m, p, z, width, d):
    m.line(p.WOOD, [(-width/2, 0, z), (width/2, 0, z)], d*.37, 14)
    for hand in HANDS:
        m.line(p.BRASS, [(hand*x, 0, z) for x in (width/2-4, width/2-3, width/2-1, width/2)],
               (d*.38, d*.5, d*.5, d*.3), 14)


def _silk(m, p, number):
    w, d, h = m.row["spanCm"]
    scroll = number == 62
    _ties(m, p, w*.34, h-11)
    _roller(m, p, h-13, w, d)
    if scroll:
        _roller(m, p, 3, w, d*.92)

    # Gold blessing against indigo, double rice stamp, ink landscape.
    # The woven bindings share each seam with the corresponding cell.
    z = h-14
    draw = z-(3 if scroll else 5)
    ribbon = p.SEAM if number != 60 else p.BLUE
    if number == 57:
        field = [(p.BLUE, 19), (p.SEAM, 5), (_letter(p, 15), 58),
                 (p.SEAM, 5), (p.BLUE, 18), (p.SEAM, 4), (p.BLUE, draw-109)]
        width = 58
    elif number == 60:
        field = [(p.SACK, 16), (_letter(p, 2), 41), (p.SACK, 3),
                 (_letter(p, 5), 41), (p.SEAM, 4), (p.SACK, draw-105)]
        width = 41
    else:
        field = [(p.BLUE, 12), (p.PAPER, 15), (_letter(p, 12), 36), (_letter(p, 13), 36),
                 (p.PAPER, 18), (p.BLUE, draw-117)]
        width = 36

    def point(x, t, side):
        bend = sin(t*pi) if scroll else t
        y = (2.35*sin(x*.164+t*3.2) + .73*cos(.11*x-.35*t))*bend
        drop = 0
        if not scroll:
            omega = (2 if number == 57 else 1)*pi*x/width
            drop = (3.9*cos(omega*2)-.9*sin(omega))*t**4
        return x, side*.13 + y, z - draw*t + drop

    for side in HANDS:
        start = 0
        for stock, length in field:
            def height(v):
                return (start+v*length)/draw

            def panel(a, b, mat, cuts):
                m.grid(mat, (cuts, max(2, round(length/3))),
                       lambda u, v: point(side*(a+(b-a)*u), height(v), side),
                       lambda u, v: (.24*sin(pi*height(v)) if scroll else height(v)**1.45))

            half = width/2
            panel(half, -half, stock, 20)
            panel(half+2, half, ribbon, 2)
            panel(-half, -half-2, ribbon, 2)
            start += length
        assert start == draw
    m.block((0, 0, (h-12)/2), (width+4, d*.7, h-12))


def _brush_pair(m, p):
    # Two oversized hanging brushes with soft bent tips flank 春.
    w, d, h = m.row["spanCm"]
    _ties(m, p, 35, h-12)
    m.box(p.WOOD, (0, 0, h-14), (w, d*.73, 5), .9)
    m.box(p.PLANK, (0, 0, 43), (66, 8, 66), 1.1)
    for hand in HANDS:
        m.box(p.PATINA, (hand*32, 0, 43), (5, 10, 66), .75)
        m.box(p.PATINA, (0, 0, 43+hand*30), (62, 10, 6), .75)
        m.box(p.BRASS, (0, 0, 43+hand*27), (62, 10.7, 1.3), .23)
        for side in HANDS:
            m.box(p.IRON, (hand*32, 0, 43+side*30), (9, 12, 7), .7)
            m.line(p.BRASS, [(hand*32, y, 43+side*30) for y in (-d/2, d/2)], 1.3, 10)

        x = hand*47
        m.box(p.BRASS, (x, 0, h-14), (6, 11, 6), 1)
        m.line(p.CORD, [(x-1.9, 0, 74), (x, 0, 68), (x+1.9, 0, 74)], .9)
        m.turn(p.CANE, (x, 0), [(24, 3.6), (35, 2.92), (68, 2.96), (69, 2.1)], 14)
        for z in (24, 27, 64):
            m.turn(p.BRASS, (x, 0), [(z, 3.8), (z+1.4, 3.95), (z+2, 3.5)], 14)
        m.turn(p.DARK, (x, 0), [(21, 5.1), (22, 5.1), (25, 4.2)], 14)
        m.line(p.LINEN, [(x, 0, 22), (x, 0, 18), (x, 0, 15), (x-hand*1.1, 0, 10)],
               (4.2, 5.5, 5.4, 4.1), 16)
        m.line(p.IRON, [(x-hand*.9, 0, 10.8), (x-hand*2, 0, 6),
                        (x-hand*4, 0, 2), (x-hand*6, 0, .5)], (4.34, 3.2, 1.77, .33), 16)
    _print(m, p, 14, 43, 53, 4.17)
    m.block((0, 0, 41), (w-6, d*.86, 78))


def _press(m, p):
    # A paper lantern in profile. Let the light through the channels
    # between the oval ribs and the stepped blue tablet.
    _ties(m, p, 12, 86)
    for z in (14, 83):
        m.box(p.WOOD, (0, 0, z), (35, 13, 7), 1)
        m.box(p.BRASS, (0, 0, z), (38, 16, 2), .34)
    for s in HANDS:
        for a, b, r, stock in ((36, 12, 2, p.WOOD), (30, 6, 1.1, p.BRASS)):
            points = [(s*(b+(a-b)*sin(pi*i/18)**.68), 0, 15+67*i/18) for i in range(19)]
            m.line(stock, points, r, 12)
        for t in HANDS:
            m.line(p.BRASS, [(s*20.7, y, 49+t*20.7) for y in (-5, 5)], 1.1, 12)
            m.box(p.CANE, (s*27, 0, 49+t*18), (12, 5, 3.5), .45)
            m.box(p.PATINA, (0, s*4, 49+t*28), (34, 4, 4), .51)
        m.box(p.PATINA, (s*23.5, 0, 49), (4, 11, 48), .6)
        m.box(p.PATINA, (0, 0, 49+s*23.5), (47, 11, 4), .6)
    m.box(p.BLUE, (0, 0, 49), (46, 8, 46), .89)
    m.box(p.WOOD, (0, 0, 49), (32, 6, 67), .4)
    m.turn(p.BRASS, (0, 0), [(8, 3.1), (10, 2.4), (12, 3.1)], 12)
    m.turn(p.CORD, (0, 0), [(0, 4.6), (3, 4.4), (9, 2.2)], 14)
    _print(m, p, 11, 49, 42, 4.15)
    m.block((0, 0, 49), (66, 12, 76))


def _fan(m, p):
    # A tea fan with a brass pivot. A pierced crescent on either side
    # lets the window behind it shine through the ribs.
    _ties(m, p, 22, 68)
    m.box(p.WOOD, (0, 0, 66), (55, 10, 5), 1)
    m.box(p.CANE, (0, 0, 40), (43, 7, 46), .7)
    _print(m, p, 0, 40, 39, 3.66)
    for s in HANDS:
        m.box(p.PATINA, (0, 0, 40+s*21), (44, 9, 3), .45)
        m.box(p.PATINA, (22*s, 0, 40), (4, 10, 46), .55)
        # Cut the two cheeks in a shallow arc with a carved rear bead.
        arc = [(s*(22+28*sin(i/20*1.34)), 0, 66-26*(1-cos(i/20*1.34))) for i in range(21)]
        m.line(p.WOOD, arc, 2, 12)
        for n in range(0, 21, 4):
            x, y, z = arc[n]
            x0 = s*(5+.28*n)
            m.line(p.BRASS if n in (0, 20) else p.CANE, [(x0, 0, 6.5), (x, y, z)], 1.42, 10)
        m.line(p.BRASS, [(x, s*1.3, z-.9) for x, _, z in arc], .93, 10)
    m.box(p.DARK, (0, 0, 6.5), (27, 9.8, 12), 1)
    m.line(p.BRASS, [(0, y, 6.5) for y in (-7, -5, 5, 7)], (5, 6.5, 6.5, 5), 20)
    m.block((0, 0, 40), (93, 10, 56))


def build(m, p):
    number = m.number+1
    if number in (57, 60, 62):
        _silk(m, p, number)
    else:
        {58: _brush_pair, 59: _press, 61: _fan}[number](m, p)
