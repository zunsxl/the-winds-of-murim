"""Five double-faced hanging signs for the east guild walk.

The master lettering sheet is the same one used by the harbor. In the
world frame a reader standing on -Y sees +X on the left. Reverse the
U traversal on the two outward-facing charts, keeping their winding.
"""

from __future__ import annotations

from math import cos, pi, sin

SIDES = (-1, 1)


def _ink(stock, mark):
    index, (left, top, right, bottom) = stock.cell(mark, 3)
    return index, (right, top, left, bottom)


def _bridle(m, p, span, height, thick):
    """A single hanging eye with two lengths of hemp at the end blocks."""
    eye = m.row["spanCm"][2]
    for hand in SIDES:
        u = hand*span
        m.line(p.CORD, [(u, 0, height-2), (u*.53, 0, height+4.1), (0, 0, eye-1.65)], 1.04)
        m.box(p.BRASS, (u, 0, height-.7), (4.8, thick, 5.6), .62)
        m.turn(p.DARK, (u, 0), [(height+1.4, 1.7), (height+2.4, 1.5)], 10)
    m.turn(p.BRASS, (0, 0), [(eye-3, 1.8), (eye-2, 2.4), (eye-.5, 2.3), (eye, 1.85)], 12)


def _banner(m, p, courier):
    w, depth, h = m.row["spanCm"]
    _bridle(m, p, w*.32, h-11, depth*.83)
    m.box(p.WOOD, (0, 0, h-12), (w, 5.4, 5.2), .82)
    for side in SIDES:
        m.box(p.BRASS, (side*(w/2-2.4), 0, h-12), (4, depth, 6), .87)
    for i in (-1, 0, 1):
        m.box(p.CANE, (i*w*.32, 0, h-15), (5.5, 5.9, 10.2), .88)

    # The ship mark has a trailing blue hem. Two stacked characters on
    # the courier's cloth give the direction of the southbound service.
    bands = ([(p.SACK, 16, 4), (_ink(p, 10), 43, 12), (_ink(p, 9), 43, 12),
              (p.SEAM, 8, 3), (p.BLUE, h-128, 8)] if courier else
             [(p.BLUE, 19, 5), (_ink(p, 8), 46, 12), (p.BLUE, 23, 6),
              (p.SEAM, 6, 2), (p.BLUE, h-112, 8)])
    length = h-18
    for side in SIDES:
        def point(u, t):
            x = side*(.5-u)*w*(.89-.043*t)
            arc = 2*pi*x/w
            y = side*.18 + (1.34*sin(1.2*arc+.8*t)+.66*cos(2*arc-.2))*t
            curl = 3.4*cos(arc*(2 if courier else 1)) + 1.6*sin(2.8*arc)
            return x, y, length*(1-t)+curl*t**4
        offset = 0
        for material, size, rows in bands:
            def progress(v):
                return (offset+v*size)/length
            m.grid(material, (16, rows), lambda u, v: point(u, progress(v)),
                   lambda u, v: progress(v)**1.4)
            offset += size
        assert offset == length
    m.block((0, 0, h/2), (w*.9, depth*.67, h))


def _label(m, p, marks, x, y, z, width):
    for side in SIDES:
        for j, mark in enumerate(marks):
            # The first character is on the reader's right on both faces.
            center = (len(marks)-1-2*j)*width*.525
            def panel(u, v):
                return x+side*(center+(.5-u)*width), side*y, z+(.5-v)*width
            m.grid(_ink(p, mark), (1, 1), panel)


def _plaque(m, p, tea):
    w, d, h = m.row["spanCm"]
    height = h-12
    _bridle(m, p, w*.31, h-11, d*.63)
    m.box(p.PLANK, (0, 0, height/2), (w-4, 8, height-4), .95)
    for z in (2, height-2):
        # Run continuous grain along the long rails. The small dark
        # stock cut for the eye is too narrow for a board of this span.
        m.box(p.WOOD, (0, 0, z), (w, d*.82, 4), .96)
        m.box(p.BRASS, (0, 0, z+(.99 if z==2 else -.99)), (w-5, d*.87, .86), .15)
    for end in SIDES:
        m.box(p.PATINA, (end*(w/2-5.5), 0, height/2), (8, d*.94, height), 1.2)
        for side in SIDES:
            # Brass straps with folded corners, or the clipped joinery
            # and stepped timber lozenge of the shipper's board.
            for z in (6, height-6):
                m.box(p.BRASS, (end*(w/2-6), side*d*.435, z), (11, d*.13, 6), .67)
                m.box(p.IRON, (end*(w/2-6), side*d*.47, z), (2.4, d*.088, 2.4), .5)
            x = end*(w*.35)
            if tea:
                for i in (-1, 1):
                    m.box(p.BRASS, (x+3.2*i, side*4.4, height/2), (2.4, 1.2, height-6), .32)
                for z in (9, height-9):
                    m.box(p.PATINA, (x, side*4.8, z), (10, 1.8, 4), .5)
            else:
                for scale, material in ((1, p.PATINA), (.48, p.BRASS)):
                    path = [(x+i*8*scale, side*4.4, height/2+j*14*scale)
                            for i, j in ((0, 1), (1, 0), (0, -1), (-1, 0), (0, 1))]
                    m.line(material, path, 1.15, 8)
    _label(m, p, (0, 9) if tea else (8, 9), 0, 4.18, height/2, height-11)
    m.block((0, 0, height/2), (w-2, d*.89, height))


def _blessing(m, p):
    w, d, h = m.row["spanCm"]
    _bridle(m, p, 25, h-12, 10)
    z = (h-12)/2
    m.box(p.PLANK, (0, 0, z), (57, 8, 57), 1)
    for hand in SIDES:
        m.box(p.WOOD, (0, 0, z+hand*(z-2.5)), (w, 13, 5), .65)
        m.box(p.WOOD, (hand*35, 0, z), (5, 13, h-13), .7)
        for u in (-1, 1):
            m.box(p.BRASS, (hand*35, 0, z+u*(z-4)), (9, d, 7), 1)
        # Small through-lights between the outer frame and raised tablet.
        for t in (-1, 0, 1):
            m.box(p.PATINA, (hand*30, 0, z+21*t), (8, 6, 4), .46)
            m.box(p.PATINA, (t*21, 0, z+hand*31), (4, 6, 8), .46)
        m.box(p.PATINA, (hand*27, 0, z), (4, 11, 58), .55)
        m.box(p.PATINA, (0, 0, z+hand*27), (56, 11, 4), .55)
    _label(m, p, (15,), 0, 4.18, z, 50)
    m.block((0, 0, z), (76, 13, h-12))


def build(m, stock):
    number = m.number + 1
    if number in (52, 55):
        _banner(m, stock, number == 55)
    elif number in (53, 54):
        _plaque(m, stock, number == 53)
    elif number == 56:
        _blessing(m, stock)
    else:
        raise ValueError(m.row["id"])
