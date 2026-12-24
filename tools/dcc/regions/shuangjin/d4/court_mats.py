"""Six bound shop runners, 7 mm including the woven motifs.

Use the same panels and trimmed selvedges as the D3 runners. The marks
are local to these counters. No passable floor is raised in collision.
"""

from math import cos, sin, tau

from regions.shuangjin.d3.matting import _band, _fitted_panel


def _stroke(m, start, end, width, tile, tip=.89):
    x, y = start
    u, v = end[0]-x, end[1]-y
    length = (u*u+v*v)**.5
    rings = []
    for z, shrink in ((.49, 1), (.598, .96)):
        ring = []
        for t, r in ((0, -.24), (.29, -1), (1, -tip), (1, tip), (.29, 1), (0, .24)):
            half = width*.5*r*shrink/length
            ring.append((x+t*u-v*half, y+t*v+u*half, z))
        rings.append(ring)
    m.loft(rings, tile)


def _roundel(m, x, y, radius, colour, centre, count):
    for i in range(count):
        a = tau*i/count
        def radial(scale):
            return x+radius*scale*cos(a), y+radius*scale*sin(a)
        _stroke(m, radial(.19), radial(1), radius*.32, colour, .06)
    m.spin((x, y, .49), (radius*.43, radius*.43, .15),
           ((.96, 0), (1, .77), (.94, 1)), centre, 16)


def _frond(m, x, y, s):
    _stroke(m, (x, y), (x+21*s, y+73), 2.85, 5)
    for i in range(5):
        u, v = x+(3+i*3.64)*s, y+11+12.4*i
        for t in (-1, 1):
            dx = s*(12+5*sin(i)+5*t)
            _stroke(m, (u, v), (u+dx*t, v+14.3-3*t), 5.3-i*.44, 5 if t>0 else 8, .09)


def make(m, number):
    w, d, _ = m.size
    if number == 39:
        _fitted_panel(m, 4, 12, 13, 5, 6)
        for sign in (-1, 1):
            y = sign*(d/2-62)
            _roundel(m, 0, y, 33, 5, 7, 12)
            for side in (-1, 1):
                _band(m, side*61, y, .49, 39, 4, .17, 13)
    elif number == 40:
        # Five joined widths of reed with dark ties and a long pen stroke.
        _fitted_panel(m, 9, 10, 7, 5, 5, widths=3)
        for i in range(1, 5):
            _band(m, 0, (i/5-.5)*(d-22), .49, w-18, 2.3, .14, 10)
        for s in (-1, 1):
            _stroke(m, (-35, s*213), (44, s*190), 6.7, 7)
            _stroke(m, (-27, s*211), (-47, s*209), 12.2, 7, .09)
    elif number == 41:
        _fitted_panel(m, 6, 5, 10, 4, 4)
        for side in (-1, 1):
            for i in range(5):
                m.block((side*60, (i-2)*50, .48), (18, 39, .14), 10, .09)
                m.block((side*60, (i-2)*50, .61), (12, 31, .07), 5, .09)
    elif number == 42:
        _fitted_panel(m, 5, 13, 11, 7, 4)
        for s in (-1, 1):
            _roundel(m, 0, s*98, 23, 7, 4, 5)
            for t in (-1, 1):
                _roundel(m, t*59, s*97, 13, 6, 7, 5)
    elif number == 43:
        _fitted_panel(m, 6, 10, 4, 5, 5)
        for y in (-132, 129):
            for k in (-1, 1):
                _stroke(m, (k*16, y), (k*33, y+26), 3.14, 4)
            for dy, span in ((0, 36), (-6, 41), (26, 72)):
                _band(m, 0, y+dy, .49, span, 4, .165, 4)
            for x in (-12, 0, 12):
                _stroke(m, (x, y+32), (x+6, y+52), 3.2, 5, .08)
    elif number == 44:
        _fitted_panel(m, 4, 8, 10, 5, 6)
        for sign in (-1, 1):
            y = 157*sign-37
            _frond(m, -sign*2, y, sign)
            _frond(m, -sign*29, y-14*sign, -sign)
    else:
        raise ValueError(m.row["id"])
