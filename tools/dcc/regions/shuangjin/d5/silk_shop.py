"""Stock, fixtures and tools in the D5 cloth merchant's ground-floor room."""
from math import cos, pi, sin, tau

from build_shuangjin_details import BRASS, CLAY, DISK, IRON, JADE, WOOD, region
from .weaving import (
    BORDER, CLOUD, DENIM, FLOWER, LEAF, LINEN, MADDER, PEONY, SAGE, SIDE, STRIPE,
    _axle, _bobbin, _cloth, _felloe, _rail,
)


def _bolt(m, x, y, z, width, radius, tile, trim=LINEN):
    """Wound around a hollow tube. Carry one continuous repeat over the roll."""
    sides = 24
    first, start = len(m.verts), len(m.faces)
    m.loft([[(x+s*width/2, y+radius*cos(a), z+radius*sin(a))
             for a in (i*tau/sides for i in range(sides))] for s in SIDE], tile)
    l, t, r, b = region(tile)
    for i in range(sides):
        for k in range(start+i*2, start+i*2+2):
            uvs = []
            for n in m.faces[k]:
                end, j = divmod(n-first, sides)
                u = r-.01 if end else l+.01
                v = 1-t-.01-(b-t-.02)*(sides if j < i else j)/sides
                uvs.append((u, v))
            m.face_uvs[k] = uvs
    for s in SIDE:
        q = x+s*width/2
        _axle(m, y, z, 1.8, radius*.31, LINEN, x=q)
        _axle(m, y, z, 1.92, radius*.22, WOOD, x=q)
        curl = []
        for i in range(37):
            a = i*tau/15
            rho = radius*(.31+.67*i/36)
            curl.append((q, y+rho*cos(a), z+rho*sin(a)))
        m.cord(curl, .2, tile, 5)
        _axle(m, y, z, 1.3, radius+.16, trim, x=q-s*2.8, sides=sides)


def _fold(m, x, y, z, width, depth, h, tile):
    """Round the two folds and tuck the ends together under the length."""
    m.block((x, y, z), (width-.45, depth-1.5, h), tile, .8)
    r = .36*h
    d = depth/2-r
    section = [(y+u, z+v) for u, v in (
        (-d+r, .3), (-d, .36), (-d-r*.68, .66), (-d-r, r),
        (-d-r, h-r), (-d-r*.65, h-.62), (-d, h-.28), (d, h-.28),
        (d+r*.65, h-.62), (d+r, h-r), (d+r, r), (d+.67*r, .62),
        (d, .3), (d-r*2, .3))]
    _cloth(m, x, width, section, tile, .69)


def _pull(m, x, y, z, s):
    """A hinged bail with a round escutcheon at either end."""
    for t in SIDE:
        q = x+t*6.3
        m.cord([(q, y, z), (q, y+s*.66, z)], 2.63, BRASS, 16)
        m.cord([(q, y, z), (q, y+s*2.8, z)], .9, IRON, 10)
    m.cord([(x+dx, y+s*dy, z+dz) for dx, dy, dz in (
        (-6.3, 1.78, .15), (-6.9, 2.14, -1.7), (-5.6, 2.83, -3.6),
        (-3.4, 3, -4.57), (3.4, 3, -4.57), (5.6, 2.83, -3.6),
        (6.9, 2.14, -1.7), (6.3, 1.78, .15))], .78, BRASS, 9)


def _counter(m):
    """An unbroken measuring surface, open front cubbies, drawers facing staff."""
    m.block((0, 0, 87), (151, 78, 7), WOOD, 1.1)
    m.block((0, 0, 84), (147, 74, 4), WOOD, .77)
    m.block((0, 0, 82), (144, 71, 3.5), WOOD, .53)
    for s in SIDE:
        x = 66*s
        for t in SIDE:
            y = 31*t
            m.block((x, y, 0), (9, 9, 86), WOOD, .78)
            m.block((x, y, 0), (10, 10, 7), WOOD, .56)
            m.block((x, y, 6), (10.4, 10.4, 2), BRASS, .26)
            m.block((x, y, 74), (10, 10, 3), WOOD, .38)
            m.hulls.append(((x, y, 0), (10, 10, 12)))
        m.block((x, 0, 12), (5.8, 61, 62), WOOD, .66)
        for z in (13, 61, 76):
            m.block((x, 0, z), (8.8, 58, 6), WOOD, .55)
        for y in (-20, 20):
            m.block((69*s, y, 19), (2.5, 3.2, 44), WOOD, .5)
        for t in SIDE:
            _rail(m, (69*s, 0, 21), (69*s, t*17, 40), 2.6, 3)
            _rail(m, (69*s, t*17, 40), (69*s, 0, 59), 2.6, 3)
        _axle(m, 0, 40, 1.8, 4.8, BRASS, x=69*s)
        _axle(m, 0, 40, 2, 2.8, JADE, x=69*s)
    for z in (11, 36, 61):
        m.block((0, 0, z), (134, 68, 4.5), WOOD, .54)
        m.block((0, -34, z+.51), (125, 2, 3), WOOD, .37)
    m.block((0, 3, 15), (128, 3, 50), WOOD, .44)
    for x in (-21, 21):
        m.block((x, 0, 14), (3, 67, 51), WOOD, .38)
    m.block((0, -32, 64), (129, 5.4, 19), WOOD, .6)
    # A single jade boss between the mouldings leaves the stock easy to read.
    for s in SIDE:
        m.block((s*33.5, -34.68, 72), (50, 1.04, 2), WOOD, .28)
        for t in SIDE:
            _rail(m, (0, -34.84, 73+7.3*t), (s*10.8, -34.84, 73), 1.6, 1.21)
            m.cord([(s*56, -34, 73+4.7*t), (s*56, -35.49, 73+4.7*t)], .76, BRASS, 9)
    m.cord([(0, -34, 73), (0, -35.6, 73)], 4.54, BRASS, 18)
    m.cord([(0, -35.42, 73), (0, -36.26, 73)], 3.18, JADE, 18)
    for i, x in enumerate((-42, 0, 42)):
        m.block((x, 10, 65), (40, 44, 16), WOOD, .63)
        m.block((x, 32, 65.5), (40.7, 4, 15.5), WOOD, .58)
        m.block((x, 34, 67.3), (36, .89, 11.9), WOOD, .46)
        _pull(m, x, 34.35, 75, 1)
        # Show folded lengths on the guest side and bound stock behind.
        for j in range(3):
            _fold(m, x+cos(i+j), -16.5+j%2, 15.5+5.8*j, 34-j, 30-j, 5.8,
                  (LINEN, PEONY, DENIM, SAGE, STRIPE)[i+j])
        _bolt(m, x, -18, 49.1, 34, 8.6, (LEAF, CLOUD, PEONY)[i])
        _fold(m, x, 17, 15.5, 35, 28, 5.8, (DENIM, SAGE, LINEN)[i])
        _fold(m, x, 18, 40.5, 33, 26, 7.3, (FLOWER, STRIPE, LINEN)[i])
    m.hulls.extend([((0, 0, 11), (140, 70, 75)), ((0, 0, 86), (151, 78, 8))])


def _brocade(m, x, width, path, tile=CLOUD):
    # Cut from the same batch as the length on the weaver's breast beam.
    _cloth(m, x, width*.79, path, tile, .66)
    for s in SIDE:
        _cloth(m, x+s*width*.445, width*.102, path, BORDER, .73)
        _cloth(m, x+s*width*.495, width*.016, path, LINEN, .64)


def _lengths(m):
    """One bolt open for measuring. Stack the other lengths by colour."""
    for i, tile in enumerate((DENIM, STRIPE, SAGE)):
        _fold(m, -19.4+i%2, 1+i%2, i*4.24, 44-i, 50-i, 4.24, tile)
    _bolt(m, -19, 12.4, 24.94, 42, 12, CLOUD, DENIM)
    path = [(23.2, 30.3), (21, 34.1), (17.3, 36.62), (12.68, 37.67),
            (7.8, 36.95), (3.1, 33.94), (.47, 29.11), (-1.47, 21.2),
            (-5.3, 15.26), (-9.2, 13.18), (-20, 13.13), (-23.65, 12.53),
            (-25.3, 10.2), (-26.6, 1.84), (-26, .55)]
    _brocade(m, -19, 41.8, path)
    for i, tile in enumerate((MADDER, FLOWER, LINEN, PEONY)):
        _fold(m, 23.4+.76*cos(i), -.5+i%2, i*4.82, 35-1.3*i, 48-i, 4.82, tile)
    for y, tile in ((12, SAGE), (-10, PEONY)):
        _bolt(m, 22.3, y, 27.7, 33.2, 8.3, tile)
    # Small bronze weights keep the opened length from curling back up.
    for x in (-33, -5):
        m.spin((x, -14.4, 13.37), (6, 6, 3.7),
               [(1, 0), (1, .21), (.78, .64), (.64, .72), (.41, .9), (.45, 1)], BRASS, 12)
    m.hulls.extend([((-19.5, .4, 0), (43, 49, 13)), ((-19, 12, 13), (41, 23, 23)),
                    ((23, 0, 0), (34, 46, 19)), ((23, 0, 19), (34, 38, 16))])


def _measure(m):
    """A stamped rule, pivot shears and a pin cushion on a cutting board."""
    m.block((0, 0, 0), (47, 58, 2.2), WOOD, .61)
    m.block((6.5, -1.2, 2.15), (31, 50, .44), SAGE, .23)
    m.block((-16.4, .1, 2.15), (8.3, 54.6, 1.34), WOOD, .36)
    for s in SIDE:
        m.block((-16.4, .1+s*26.3, 2.2), (8.59, 2.18, 1.5), BRASS, .15)
    for i in range(41):
        mark = 4 if i%5 == 0 else 2 if not i%2 else 1.35
        m.block((-12.62-mark/2, -23.7+i*1.19, 3.46), (mark, .23, .14), IRON, .04)
        if not i%5:
            m.spin((-18, -23.7+i*1.19, 3.48), (.89, .89, .15), DISK, BRASS, 8)
    x, y = 8.4, 2.1
    for s in SIDE:
        h = 3.23+.32*s
        blade = []
        for distance, offset, w in ((-25, 3.2, .29), (-18, 3, 1.1),
                                    (-5, 1.46, 1.45), (.34, 0, 1.95), (3, -1.34, 1.13)):
            cx = x+offset*s
            blade.append([(cx+u*w, y+distance, h+v) for u, v in
                          ((-1, -.23), (-.87, .29), (.89, .29), (1, -.23))])
        m.loft(blade, IRON)
        m.cord([(x-1.2*s, y+2.35, h), (x-3.9*s, y+6.4, 3.31), (x-5*s, y+8.36, 3.3)],
               .98, IRON)
        m.cord([(x-5.16*s+3.68*cos(t), y+13.5+6.05*sin(t), 3.39)
                for t in (tau*j/24 for j in range(25))], .88, BRASS, 9)
    m.spin((x, y, 2.55), (2.89, 2.89, 2.39), DISK, BRASS, 16)
    m.block((x, y, 4.91), (1.56, .29, .11), IRON, .04)
    # A pin head above the red cushion catches the light.
    m.spin((-5.4, 15.4, 2.15), (12.4, 13, 6.56),
           [(.6, 0), (.91, .1), (1, .45), (.92, .71), (.73, .9), (.34, 1)], MADDER, 20, .08)
    for i, (a, b, h) in enumerate(((-8, 16, 11), (-6, 13, 12.3), (-3, 16, 12), (-4, 19, 11.4))):
        m.cord([(-5.4, 15.4, 5.6), (a, b, h)], .129, IRON, 6)
        m.spin((a, b, h-.43), (1.16, 1.16, 1.1), DISK, JADE if i%2 else BRASS, 9)
    for j in range(2):
        q = -5-j*1.47
        m.spin((q, -14+j*11, 2.48), (8, 8, 4.68),
               [(.87, 0), (1, .11), (.91, .52), (.36, .74), (.3, 1)], BRASS, 12)
    m.hulls.extend([((0, 0, 0), (47, 58, 3)), ((-5, 15, 3), (12, 12, 6)),
                    ((7, 4, 3), (18, 36, 1.3))])


def _drape(m, x, width, path, tile, phase):
    """Loose across the lower rail, pulled smooth where it meets the roller."""
    from math import dist

    fractions = [0., .016, *(.116+.768*i/16 for i in range(17)), .984, 1.]
    stops = len(fractions)
    rings, run = [], [0.]
    for i, (y, z, ripple) in enumerate(path):
        if i:
            run.append(run[-1]+dist(path[i-1][:2], (y, z)))
        a, b = path[max(0, i-1)][:2], path[min(i+1, len(path)-1)][:2]
        dy, dz = (b[1]-a[1])/dist(a, b), (a[0]-b[0])/dist(a, b)
        ring = []
        for side in SIDE:
            for t in (fractions if side < 0 else reversed(fractions)):
                fold = .82*sin(tau*2.7*t+phase)+.24*sin(tau*4*t-phase)
                r = side*.36+ripple*fold
                ring.append((x+width*(t-.5), y+dy*r, z+dz*r))
        rings.append(ring)
    first, start = len(m.verts), len(m.faces)
    m.loft(rings, LINEN)
    # The embroidered selvedges and field share vertices all round the hem.
    # Split the repeat at the top and at the midpoint of the long front.
    for i in range(len(path)-1):
        for j in range(stops-1):
            weave = (LINEN, BORDER, tile)[min(j, stops-2-j, 2)]
            left = fractions[j] if weave != tile else .116
            right = fractions[j+1] if weave != tile else .884
            a, b = (0, 5) if i < 5 else (5, 10) if i < 10 else (10, len(path)-1)
            l, t, r, bottom = region(weave)
            for edge in (j, 2*stops-2-j):
                k = start+4*stops*i+2*edge
                for face in (k, k+1):
                    coords = []
                    for n in m.faces[face]:
                        line, idx = divmod(n-first, 2*stops)
                        u = (fractions[min(idx, 2*stops-1-idx)]-left)/(right-left)
                        v = (run[line]-run[a])/(run[b]-run[a])
                        if weave == BORDER:
                            coords.append((.012+.476*v, .046+.158*u))
                        else:
                            coords.append((l+.01+(r-l-.02)*u, 1-t-.01-(bottom-t-.02)*v))
                    m.face_uvs[face] = coords
                    m.tiles[face] = weave


def _display(m):
    """A pair of long silks thrown over the rollers of a pegged display frame."""
    for s in SIDE:
        x = 68*s
        m.block((x, 0, 0), (12, 59, 7), WOOD, .85)
        m.block((x, 1, 6), (10, 44, 5), WOOD, .61)
        m.block((x, 7, 9), (8, 9, 188), WOOD, .72)
        m.block((x, 7, 192), (10, 12, 6), WOOD, .63)
        m.block((x, 7, 198), (8.8, 10, 6), WOOD, .51)
        m.block((x, 7, 203), (10.5, 12, 3), BRASS, .46)
        for t in SIDE:
            _rail(m, (x, t*21, 9), (x, 7, 66), 4.7, 5.5)
            _axle(m, 7, 31+t*11, 4.35, 2.2, BRASS, x=x+s*2.66, sides=12)
        m.hulls.extend([((x, 0, 0), (12, 59, 7)), ((x, 7, 7), (8, 9, 197))])
    m.block((0, 7, 192), (155, 9, 6), WOOD, .59)
    m.block((0, 6, 32), (141, 7, 9), WOOD, .5)
    m.block((0, 1, 15), (140, 43, 4.8), WOOD, .59)
    _axle(m, 7, 178, 153, 3.)
    for s in SIDE:
        _axle(m, 7, 178, 4, 5.09, BRASS, x=s*73)
        m.block((68*s, -2, 61), (5, 28, 7), WOOD, .57)
        _axle(m, -10, 64, 5, 4.15, BRASS, x=s*71)
    _axle(m, -10, 64, 145, 3.56)
    for s in SIDE:
        x = s*31.2
        cloth = CLOUD if s > 0 else PEONY
        _bolt(m, x, 7, 178, 58, 9., cloth, DENIM)
        path = [(20, 110+s*7, 0), (17.4, 158, .5), (16.22, 178, 0),
                (15.55, 181.55, 0), (12.33, 185.83, 0), (7, 187.42, 0),
                (1.32, 185.52, 0), (-2.3, 180.53, 0), (-3.66, 172, .76),
                (-5.44, 151, 2.01), (-8.24, 120, 2.46), (-11.38, 97, 2.21),
                (-13.24, 75, .67), (-13.84, 64.6, 0), (-14.6, 59, .56),
                (-15.72, 52, 1.1), (-17.1, 47+s*4, 0)]
        _drape(m, x, 57.2, path, cloth, s)
        for i, tile in enumerate((SAGE, STRIPE if s > 0 else FLOWER, LINEN)):
            _fold(m, x+.7*i, -.74, 19.8+i*5.4, 53-i*2, 36-2*i, 5.4, tile)
    m.hulls.extend([((0, 6, 192), (155, 9, 6)), ((0, 0, 15), (139, 42, 22)),
                    ((0, -8, 43), (131, 13, 126)), ((0, 7, 169), (143, 19, 18))])


def _samples(m):
    """A narrow stair-side rack of short bolts, stepped for viewing from above."""
    for s in SIDE:
        x = s*62.
        m.block((x, 0, 0), (10.6, 45, 6.4), WOOD, .67)
        m.block((x, 0, 5), (9, 38, 3.6), WOOD, .55)
        _rail(m, (x, -14.1, 5), (x, 13.7, 118), 6.4, 7.9)
        _rail(m, (x, 17, 5), (x, 12, 113), 5, 5.1)
        m.block((x, 13, 115), (9, 11, 5), WOOD, .56)
        m.block((x, 13, 119), (6, 8, 4), WOOD, .37)
        m.hulls.extend([((x, 0, 0), (10.6, 45, 7)), ((x, 14.5, 7), (5, 5, 110))])
    m.block((0, 13, 110), (138, 6, 6), WOOD, .67)
    m.block((0, 16, 12), (131, 4.94, 6), WOOD, .6)
    m.hulls.extend([((0, 13, 110), (138, 6, 6)), ((0, 16, 12), (130, 5, 6))])
    palettes = ((SAGE, LINEN, LEAF), (PEONY, STRIPE), (DENIM, FLOWER, MADDER))
    for i, row in enumerate(palettes):
        y, z = i*8.4-9.6, 25+i*34
        _axle(m, y, z, 137, 1.89)
        for s in SIDE:
            _axle(m, y, z, 2.8, 3.2, BRASS, x=s*66)
            _axle(m, y, z, 3.4, 1.36, JADE, x=s*66)
        pitch = 116/len(row)
        r = 11.1-i*.66
        for j, tile in enumerate(row):
            x = (j-(len(row)-1)*.5)*pitch
            _bolt(m, x, y, z, pitch-4, r, tile, DENIM if tile in (STRIPE, LINEN) else LINEN)
            # Tie the swatch onto the roll with a small linen loop.
            if (i+j)%2:
                continue
            q = x+pitch*.19
            sample = [(y+r, z+.6), (y+r*.79, z+r*.73), (y+r*.51, z+r*.92),
                      (y, z+r+.32), (y-.58*r, z+.87*r), (y-.91*r, z+.56*r),
                      (y-r-.45, z-.1), (y-r+.04, z-6.3), (y-r-.5, z-14.2)]
            _cloth(m, q, 8.91, sample, tile)
            _axle(m, y, z, 1.16, r+.56, LINEN, x=q-2.82, sides=24)
            m.cord([(q, y-r, z-3), (q, y-r-1.2, z-3)], .7, BRASS, 10)
        m.hulls.append(((0, y, z-r), (128, 2*r, 2*r)))


def _plum(m):
    """Raised red stitches on stretched silk, with the last petal unfinished."""
    branches = [
        [(-13.2, -12), (-7.5, -8), (-4, -3), (2, .5), (5, 7), (10.5, 10)],
        [(-4, -3), (-5.8, 2), (-4, 7.3), (-7, 11)],
        [(-1, -1.4), (7.9, -2.4), (11, 1.5)],
        [(-5.5, 2.3), (-11.5, 4.4)],
    ]
    for path in branches:
        m.cord([(x, -.21, z) for x, z in path], .32, CLAY, 6)
    for i, (x, z, size) in enumerate(((-5.7, -4.8, 3.8), (-9.8, 3.7, 2.7), (-3, 7, 3.5),
                                       (5.2, 5.6, 3.5), (10, 10.3, 1.8), (9.4, .4, 3.3))):
        for k in range(4 if i == 5 else 5):
            a = i+tau*k/5
            path = []
            for j in range(9):
                b = tau*j/8
                u, v = size*(.54+.4*cos(b)), size*.235*sin(b)
                path.append((x+u*cos(a)-v*sin(a), -.43, z+u*sin(a)+v*cos(a)))
            m.cord(path, .36, MADDER, 6)
        m.cord([(x, .06, z), (x, -.76, z)], size*.156, BRASS, 8)
    m.cord([(5.6, -.1, -1.8), (8.6, -1.7, -1.27), (12.65, -2.82, .52)], .103, IRON, 7)
    m.cord([(12.5, -2.73, .48), (12.65, -3.05, .09), (12.68, -3.3, -.79),
            (12.54, -3.5, -2.51), (12.22, -3.73, -4.51), (11.7, -4.1, -5.94),
            (10.83, -4.31, -6.73), (10.02, -4.37, -6.94), (9.08, -4.16, -6.67),
            (8.43, -3.68, -5.88), (8, -3.12, -4.6), (8.05, -2.21, -2.96),
            (8.54, -1.02, -1.43), (8.9, -.43, -.61)], .151, MADDER, 6)


def _hoop(m):
    """Tilting needlework frame with an unfinished sprig, two reels and scraps."""
    m.block((0, 0, 0), (57, 34, 3.35), WOOD, .61)
    for s in SIDE:
        x = s*23.2
        m.block((x, 4, 3), (5, 8, 34), WOOD, .59)
        m.block((x, 4, 35), (5.5, 9, 2.3), WOOD, .36)
        _rail(m, (x, 13, 3), (x, 4, 17), 4.3, 3.77)
        _axle(m, 4, 32, 9.2, .94, BRASS, x=x)
        _axle(m, 4, 32, 2, 2.18, BRASS, x=x+s*3.56)
        m.hulls.append(((x, 4, 3), (5, 8, 34)))
    base = len(m.verts)
    _felloe(m, 0, 0, 0, [(17.75, -1.3), (19.84, -1.3), (20, -1.05),
                          (20, 1.24), (17.75, 1.24)], WOOD)
    _felloe(m, 0, 0, 0, [(19, -1.44), (19.6, -1.44), (19.6, -1.11), (19, -1.11)], BRASS)
    m.loft([[(18.15*cos(tau*i/48), y, 18.15*sin(tau*i/48)) for i in range(48)]
            for y in (.16, -.16)], SAGE)
    for s in SIDE:
        m.block((s*1.71, 0, 19), (1.78, 2.5, 4.67), BRASS, .31)
    _axle(m, 0, 22, 8, .53, IRON)
    _plum(m)
    a = .266
    m.verts[base:] = [(x, 4+cos(a)*y+sin(a)*z, 32+cos(a)*z-sin(a)*y)
                      for x, y, z in m.verts[base:]]
    _bobbin(m, -17, -10, 3.3, 4.45, 13.5, DENIM)
    _bobbin(m, -5, -10, 3.3, 5.2, 17.26, MADDER)
    _fold(m, 11, -10, 3.35, 18, 11, 3.2, LEAF)
    _fold(m, 10.2, -9.22, 6.5, 16, 10, 3.4, PEONY)
    m.hulls.extend([((0, 0, 0), (57, 34, 3.35)), ((0, 4, 13), (36, 10, 38)),
                    ((-11, -10, 3), (21, 9, 14)), ((11, -10, 3), (18, 10, 7))])


def _packing(m):
    """An open coffer with a folding lid and a short length over the lip."""
    for s in SIDE:
        x = s*67
        for t in SIDE:
            y = 25*t
            m.block((x, y, 0), (12, 11, 8), WOOD, .86)
            m.block((x, y, 6), (13, 11.7, 4), WOOD, .71)
            m.block((x, y, 9), (10, 10, 40), WOOD, .76)
            for z in (12, 42):
                m.block((x, y, z), (11, 11, 6.4), BRASS, .46)
                m.cord([(x, y, z+3.1), (x, y+t*6, z+3.1)], .89, IRON, 8)
            m.hulls.append(((x, y, 0), (12, 11, 11)))
        m.block((x, 0, 10), (6, 54, 37), WOOD, .67)
        m.block((64*s, 0, 14), (1.7, 47, 32), MADDER, .43)
        m.block((0, s*27, 9), (135, 5, 38), WOOD, .74)
        m.block((0, s*24.3, 14), (129, 1.45, 32), MADDER, .42)
        m.block((0, s*29, 21), (110, 3.1, 17), WOOD, .57)
        for y in (-18, 18):
            m.block((s*70, y, 15), (1.71, 4.2, 30), BRASS, .36)
        _pull(m, x*.65, -30.42, 32, -1)
    m.block((0, 0, 8), (148, 62, 4.18), WOOD, .71)
    for s in SIDE:
        m.block((0, s*27.5, 45), (146, 7, 4.18), WOOD, .61)
        m.block((s*67, 0, 45), (9, 53, 4.18), WOOD, .62)
    # The upper rim is open. Make a flat red bed under the packed lengths.
    m.block((0, 0, 10.04), (132, 52, 4.76), MADDER, .74)
    # Two half-depth panels fold together at the hinge line.
    for i, y in enumerate((24.4, 29.2)):
        m.block((0, y, 49.11), (142, 4.53, 31), WOOD, .73)
        m.block((0, y, 78), (145, 5.14, 3.6), WOOD, .51)
        for s in SIDE:
            m.block((54*s, y, 49.68), (7.3, 5.31, 31.9), BRASS, .34)
            for z in (53, 75):
                m.cord([(54*s, y, z), (54*s, y+3.21*(2*i-1), z)], .92, IRON, 9)
    m.block((0, 22, 52), (100, .96, 24), MADDER, .4)
    for s in SIDE:
        _axle(m, 26.86, 49.35, 17, 2.14, BRASS, x=40*s)
        _axle(m, 26.86, 80.45, 12, 1.55, BRASS, x=57*s)
        m.block((58*s, -29.5, 15), (4.2, 2.77, 29), BRASS, .46)
    m.block((0, -30.53, 28), (13, 2, 18), BRASS, .59)
    m.block((0, -31.61, 32), (6, 1.3, 3), IRON, .42)
    for i, colors in enumerate(((LINEN, CLOUD, SAGE), (DENIM, LINEN, STRIPE), (SAGE, FLOWER, MADDER))):
        x = (i-1)*42
        for j in range(6-i%2):
            _fold(m, x+.79*cos(j), -.9+.62*sin(j), 14.8+j*6.23, 38, 41-j*.42, 6.23, colors[j%3])
    _bolt(m, 0, 6, 54.92, 36, 8.84, LEAF)
    section = [(17, 52.41), (-14, 52.51), (-19, 52.07), (-24, 50),
               (-28, 49.56), (-30.5, 48.7), (-31.91, 46.3), (-33.46, 37.4)]
    _brocade(m, -36.4, 30, section, PEONY)
    m.hulls.extend([((0, 0, 8), (147, 61, 43)), ((0, 26.5, 49), (144, 10, 32.4)),
                    ((0, 6, 51), (37, 17, 11))])


def make_article(m):
    makers = (_counter, _lengths, _measure, _display, _samples, _hoop, _packing)
    makers[int(m.row['id'][-2:])-1](m)
