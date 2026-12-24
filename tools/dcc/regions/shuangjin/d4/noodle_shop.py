"""The noodle maker above the almond stall, Lantern Cross."""

from math import cos, pi, sin, tau

from build_shuangjin_details import BRASS, CLAY, DISK, IRON, JADE, LINEN, WOOD

from .atelier import HANDS, INDIGO, PAPER, PLANK, REED, STRAW, dish, frame, stud, whole
from .court_kitchen import _tray


def drying(m):
    """Drape two batches over the poles. The front batch ends above the rear one."""
    w, d, h = m.size
    frame(m, 7.35)
    for s in HANDS:
        m.block((s*59, 0, 11), (5, d-10, h-20), WOOD)
        for z in (13, 20, 140, 158, 176):
            m.block((s*59, 0, z), (8, d-10, 4.05), WOOD)
        stud(m, s*59, -23.54, 159.6, 1.46, BRASS)
    m.block((0, 0, 12), (w-7, d-8, 5.5), WOOD)
    m.block((0, 0, 17.31), (w-14, d-12, 2.47), REED)
    for s in HANDS:
        m.block((0, s*21, 17.35), (w-8, 3.1, 7.35), PLANK)
    m.block((0, 0, 176), (w-8, d-11, 12.5), WOOD)
    m.block((0, -22, 177.4), (w-20, 2.8, 7.87), INDIGO)
    for u in (-51, 0, 51):
        stud(m, u, -23.4, 181, 1.22)
    for y, z, count in ((11, 144, 5), (-11, 161, 4)):
        m.cord([(-w/2+1, y, z), (w/2-1, y, z)], 2.65, STRAW, 16)
        for hand in HANDS:
            m.cord([(hand*63, y, z), (hand*65, y, z)], 3.83, BRASS, 14)
        for bunch in range(count):
            center = 22*(bunch-(count-1)/2)
            for i in range(8):
                x = center+(i-3.5)*1.87
                # Vary both cut ends. At the fold each strand actually
                # rests on the pole, with two free tails below.
                bottom = (31 if y>0 else 59)+13.72*(1+sin(bunch*2.12))+.98*(i-3.5)**2
                sway = .41*sin(x*.81)
                path = [(x-.42, y-3.17+sway, bottom+1.64*cos(x)),
                        (x-.81, y-3.02+sway, (bottom+z)*.51), (x, y-3.42, z-4.51)]
                path += [(x, y-3.32*cos(pi*j/6), z+3.32*sin(pi*j/6)) for j in range(7)]
                path += [(x, y+3.37, z-4.66), (x+.38, y+3.55, (bottom+z)*.52),
                         (x+.95, y+3.64-sway, bottom+4.5+1.76*sin(x))]
                m.cord(path, .84, (LINEN, 4, PAPER, 4)[(bunch+count)%4], 6)
    whole(m)


def _coil(m, x, y, z, radius, r, phase, finish, turns=2.8):
    """An open spiral with two loose ends, wide enough to retain its section."""
    path = []
    for i in range(43):
        a = tau*turns*i/42+phase
        d = radius*(.29+.71*i/42)
        path.append((x+d*cos(a), y+d*sin(a)*.78, z+.46*r*sin(2*a)))
    m.cord(path, r, finish, 6)


def serving(m):
    """Lacquered tray, deep celadon bowl, pickles and a pair of dark chopsticks."""
    _tray(m)
    dish(m, -14, 0, 3.05, 33, 17.43, JADE)
    m.hoop((-14, 0, 18.7), (15.84, 15.84), .55, BRASS)
    # Soup sits within the glazed rim at the widest part of the bowl.
    m.spin((-14, 0, 7.71), (28.82, 28.82, 10.8),
           ((.39, 0), (.59, .21), (.78, .53), (.94, .94), (.94, 1)), CLAY, 26)
    for k in range(3):
        _coil(m, -16+3.28*k, -3.81+.28*k, 18.31, 9.84-k*.75, .61, .87*k, 4, 2.39)
    for k in range(4):
        a = .57*k+2.8
        m.cord([(-14+12.45*cos(a+j*.18), 11.75*sin(a+j*.18), 18.29+.45*cos(j))
                for j in range(5)], .58, LINEN)
    m.spin((-19, 4.6, 17.99), (13.3, 10.91, 2.07), DISK, LINEN, 24, .08)
    m.spin((-19, 4.6, 19.7), (6.5, 6.33, 2.12),
           ((.86, 0), (1, .21), (.8, .75), (.42, 1)), BRASS, 18)
    for i in range(5):
        a = .37*i+.24
        m.block((-14+9*cos(a), 8*sin(a), 18.4), (2.6, 2.04, 1.87), 6, .28)
    dish(m, 24.56, 8, 3.04, 17.28, 6.73, CLAY)
    for i in range(6):
        a = i*1.47
        m.spin((24.5+3*cos(a), 8+3*sin(a), 4.73+i*.71),
               (5.9, 4.41, 2.42), DISK, 6 if i%3 else 4, 12)
    dish(m, 24.12, -9.54, 3.06, 14.42, 7.35, LINEN)
    m.spin((24.12, -9.54, 4.93), (10.22, 10.23, 2.64), DISK, 0, 18)
    for y in (-11, 12):
        m.block((8.87, y, 3.08), (11.62, 4.21, 2.98), JADE, .53)
    for hand in HANDS:
        x = 8.87+hand*2.45
        m.cord([(x, -16.41, 6.8), (x, 16.55, 6.8)], .86, WOOD, 10)
        m.cord([(x, -15.78, 6.8), (x, -12.91, 6.8)], 1.04, BRASS)
    whole(m)


def rolling(m):
    """Flatten a sheet into a stack, then cut long ribbons at the edge of the board."""
    w, d, _ = m.size
    for s in HANDS:
        m.block((s*31, 0, 0), (7, d-5, 10.38), WOOD)
        m.block((s*31, 0, 1.57), (7.5, d-4.5, 1.62), PLANK, .31)
        m.block((0, s*18, 5.44), (68, 4.29, 5.54), WOOD)
    m.block((0, 0, 10), (w, d, 4.1), WOOD, .76)
    for hand in HANDS:
        m.block((hand*39, 0, 13.91), (3.74, d-4, 1.68), REED)
    # Fold the sheet twice. The rounded hinge remains visible at opposite edges.
    for i in range(3):
        m.block((-14, 3.91, 14.02+i*1.17), (37.21-i*.42, 22, 1.25), 4, .42)
        if i<2:
            y = 3.91+(-10.27 if i else 10.27)
            m.cord([(-32, y, 15.1+i*1.17), (4, y, 15.1+i*1.17)], 1.36, LINEN, 10)
    for j in range(3):
        x = 8.1+j*2.5
        m.cord([(x+.45*sin(i), 18-i*3, 14.9+.36*cos(i*.65)) for i in range(10)],
               1.04, 4, 8)
    # The knife lies flat on the folded sheet, with the handle tipped
    # down to the same board as the rolling pin.
    m.block((-2.64, 3.61, 17.52), (11.8, 20.31, 1.31), IRON, .26)
    m.block((2.8, 3.61, 17.5), (1.5, 20.55, .89), LINEN, .19)
    m.cord([(-6, -5, 18.17), (-6, -11, 17.4)], 1.61, BRASS, 10)
    m.cord([(-6, -10.68, 17.41), (-6, -22, 16.09)], 2.06, WOOD, 14)
    m.cord([(-32, -16, 17.2), (-13, -16, 17.2)], 3.24, STRAW, 20)
    m.cord([(-37, -16, 17.2), (-9, -16, 17.2)], 1.34, WOOD, 12)
    for y in (-10, 10):
        for i in range(3):
            _coil(m, 25, y+i*.48, 14.94+i*1.92, 10.21-i*.58, 1.12, .6*i, LINEN, 2.05)
    m.hulls.extend([((0, 0, 0), (w, d, 18)), ((25, 0, 17.8), (20, 38, 2.21))])


PIECES = {43: drying, 44: serving, 45: rolling}
