"""Furniture shop for the Lantern Cross. Local -Y faces the customer.

All dimensions are in cm. As in the room builder, the third coordinate
of a block or collision box locates its bottom. Positive palette indices
refer to the particular woodwork, cloth or food plate of this commission.
"""
from __future__ import annotations

from math import cos, pi, sin

from build_shuangjin_details import BRASS, CLAY, DISK, IRON, JADE, LINEN, WOOD

HANDS = (-1, 1)
# Carved joinery
RED, KEY, VINE, GILT = 8, 10, 12, 13
# Sheets, wicker and indigo goods
PAPER, REED, PLANK, INDIGO, STRAW = 8, 10, 12, 13, 14


def build(m, number):
    if number in (1, 2, 3, 4, 15, 16, 17, 18):
        from .paper_trades import PIECES
    elif number in (5, 6, 7, 13, 14, 31):
        from .court_household import PIECES
    elif 19 <= number <= 26:
        from .court_kitchen import PIECES
    elif 32 <= number <= 37:
        from .sugar_shop import PIECES
    elif 38 <= number <= 42:
        from .lantern_shop import PIECES
    elif 43 <= number <= 45:
        from .noodle_shop import PIECES
    else:
        from .ink_studio import PIECES
    PIECES[number](m)
    if not m.hulls:
        raise ValueError(f"Atelier {number} has no collision")


def whole(m):
    """Bound the raw workpiece. Craft.finish fits vertices and boxes together."""
    x, y, z = zip(*m.verts)
    base = ((min(x)+max(x))*.5, (min(y)+max(y))*.5, min(z))
    m.hulls.append((base, (max(x)-min(x), max(y)-min(y), max(z)-min(z))))


def bar(m, start, end, width, depth, finish=WOOD, normal=(0, 1, 0)):
    """Cut a rectangular rail. The normal sets the face of the frame."""
    from mathutils import Vector

    a, b = Vector(start), Vector(end)
    axis = (b-a).normalized()
    right = Vector(normal).cross(axis).normalized()
    back = axis.cross(right)
    rings = [[tuple(c + (i*width/2)*right + (j*depth/2)*back)
              for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for c in (a, b)]
    m.loft(rings, finish)


def stud(m, x, y, z, r=1.1, finish=BRASS):
    m.cord([(x, y+.61, z), (x, y-.45, z)], r, finish, 12)


def pull(m, x, y, z, radius=2.75):
    """A loose hoop drops from the post partway down a drawer face."""
    stud(m, x, y, z, radius*1.16, IRON)
    stud(m, x, y-.47, z, radius, BRASS)
    m.cord([(x, y-.81, z), (x, y-2.67, z)], .71, IRON, 10)
    m.hoop((x, y-2.21, z-radius), (radius*.93, radius), .41, BRASS, True)


def drawer(m, x, y, z, w, h, face=WOOD):
    m.block((x, y+1.85, z), (w, 3.8, h), WOOD, .43)
    m.block((x, y, z+1.68), (w-3.4, .67, h-3.36), face, .19)
    for hand in HANDS:
        m.block((x+hand*(w-2)/2, y-.07, z+1.12), (1.2, .96, h-2.24), WOOD, .22)
        m.block((x, y-.07, z+h/2-0.6+hand*(h/2-1.04)), (w-.78, .96, 1.2), WOOD, .22)
    pull(m, x, y-.25, z+h*.59, min(h*.163, 2.64))


def frame(m, leg=6.9, boss=BRASS):
    """The feet sit inside the lip. Objects can bear on the entire tabletop."""
    w, d, h = m.size
    m.block((0, 0, h-4.5), (w, d, 4.5), WOOD, .79)
    m.block((0, 0, h-5.8), (w-4, d-4, 1.48), boss, .21)
    m.block((0, 0, h-9), (w-7.5, d-7.5, 3.34), WOOD, .49)
    a, b = w/2-7, d/2-7
    for hand in HANDS:
        m.block((hand*a, 0, 13), (leg*.72, b*2, leg), WOOD)
        m.block((hand*a, 0, h-17), (leg*.75, b*2, 8.1), WOOD)
        for y in (-b, b):
            x = hand*a
            m.block((x, y, 0), (leg+.59, leg+.59, 3.34), IRON)
            m.block((x, y, 3), (leg, leg, h-11), WOOD)
            m.block((x, y, 5), (leg+.4, leg+.4, .95), boss, .19)
            stud(m, x, y-leg/2, h-14, .87)


def plinth(m, z, w, d, finish=WOOD, h=4.6):
    """Stepped rail below a cabinet or at the foot of a display."""
    m.block((0, 0, z), (w-3.8, d-2, h*.59), finish, .42)
    m.block((0, 0, z+.51*h), (w, d, .49*h), WOOD, .65)


def bead(m, pos, radius, finish=BRASS):
    profile = [(max(.19, sin(pi*j/8)), .5-.5*cos(pi*j/8)) for j in range(9)]
    m.spin(pos, (2*radius, 2*radius, 2*radius), profile, finish, 12)


def blossom(m, x, y, z, r, finish, count=6):
    """Six small chased petals on the face of a joint or a drawer."""
    for j in range(count):
        a = 2*pi*j/count
        stud(m, x+r*.66*cos(a), y, z+r*.66*sin(a), .32*r, finish)
    stud(m, x, y-.13, z, r*.34, CLAY if finish == BRASS else BRASS)


def dish(m, x, y, z, d, h, finish=JADE):
    # Basin with undercut foot, rolled rim and a level inner bed at .28 h.
    rim = [(.45, 0), (.47, .07), (.44, .14), (.51, .19), (.83, .56),
           (.95, .84), (1, .95), (.99, 1), (.93, .98), (.89, .84),
           (.76, .59), (.53, .33), (.4, .28)]
    m.spin((x, y, z), (d, d, h), rim, finish, 26)


def jar(m, x, y, z, d, h, finish=CLAY, closed=True):
    rim = [(.58, 0), (.62, .04), (.63, .12), (.89, .38), (1, .65),
           (.94, .78), (.78, .83), (.62, .87), (.62, .91), (.67, .925),
           (.66, .95), (.57, .95), (.54, .86), (.77, .79), (.88, .64)]
    m.spin((x, y, z), (d, d, h), rim, finish, 24)
    if closed:
        m.spin((x, y, z+h*.93), (d*.75, d*.75, h*.06), DISK, WOOD, 20)
        m.spin((x, y, z+h*.98), (d*.23, d*.23, h*.065), DISK, BRASS, 16)


def paper_stack(m, x, y, z, w, d, h, shades=(LINEN, PAPER)):
    for i in range(6):
        m.block((x+.28*cos(i), y+.12*sin(i), z+h*i/6),
                (w-.1*i, d-.04*i, h/6+.025), shades[i % len(shades)], .08)
