"""Graded beds on the orchard stair. Dimensions in cm, working side to -Y."""

from math import cos, dist, pi, sin, tau
from random import Random

from mathutils import Vector

from build_shuangjin_doors_props import (
    BUD, CANE, CAKE, SIDES, STRAW, TEA, WOOD, cell, circle,
)
from .persimmon import (
    APPLE, DARK, GOLD, HONEY, LEAF, MOSS, OLIVE, RIPE, Z, blade, crop, direction, tree,
)

GLAZE = cell(0, 2)
CELADON = cell(1, 2)
CORD = cell(5, 2)
JADE = crop(1090, 1722, 56, 55)


def hoop(m, stock, x, y, z, radius, wire, count=22):
    loop = [(x+u*radius, y+v*radius, z) for u, v in circle(count)]
    m.line(stock, [*loop, loop[0]], wire, 5)


def lashing(m, x, y, z):
    """Two opposing turns of a narrow cord over a cane crossing."""
    for d in SIDES:
        for j in range(2):
            points = [(x+1.68*u+d*.54*v, y+2.74*v-.74, z+1.95*d*u+j*.75) for u, v in circle(9)]
            m.line(CORD, [*points, points[0]], .43, 4)


def choy_leaf(m, stock, root, angle, spread, height, width, curl):
    """A broad blade curling out from the head around a pale, fleshy rib."""
    along, across = direction(angle), direction(angle+pi/2)
    # The tip curls back on the youngest leaves and down on the older ones.
    base = Vector(root)
    rings, spine = [], []
    droop = max(0., 4-curl*.68)
    for j in range(8):
        t = j/7
        mid = (base+along*(spread*(.42*t+.58*t*t)-curl*t**4)
               + Z*(height*sin(t*1.52)+curl*(t*.42)-droop*t**4))
        tangent = (along*(spread*(.42+1.16*t)-4*curl*t**3)
                   + Z*(height*1.52*cos(t*1.52)+curl*.42-4*droop*t**3))
        normal = tangent.cross(across).normalized()
        w = width*(.09+.90*sin(pi*(t*.8+.012))**1.52)*(1-.53*t**11)
        roll = .28*sin(4*t+angle)
        rim = across*cos(roll)+normal*sin(roll)
        up = normal*cos(roll)-across*sin(roll)
        points = []
        for k in range(-2, 3):
            s = k/2
            lip = (1+.18*sin(t*14+angle*k)) if abs(k) == 2 else 1
            v = mid+s*w*rim*lip+up*(s*s*w*(.46-.24*t)+.058*w*cos((j+1)*k))
            points.append(v)
        rings.append([v-up*.13 for v in points]+[v+up*.13 for v in reversed(points)])
        spine.append(points[2]+up*.11)
    start = len(m.vertices)
    first = len(m.faces)
    m.loft(stock, rings)
    # Two continuous charts from petiole to tip. Map the edges and the
    # cut ends separately so neither face repeats a patch at every fold.
    a, b, c, d = stock[1]
    for j in range(8):
        for i in range(10):
            m.weights[start+j*10+i] = (j/7)**1.7*.46
            if j == 7 or i in (0, 5):
                continue
            index = first+2+j*10+i
            m.smooth.add(index)
            s = i-1 if i < 5 else 10-i
            u = a+(c-a)*s/4
            v = 1-d+(d-b)*j/7
            e, f = u+(c-a)*(.25 if i < 5 else -.25), v+(d-b)/7
            m.uvs[index] = [(u, v), (e, v), (e, f), (u, f)]
    m.line(JADE if stock != JADE else APPLE, spine, (1.28, 1.23, 1, .82, .63, .45, .24, .12), 5)


def choy(m):
    """Paired rows with guards of split bamboo and a lower rail for twine."""
    rng = Random(592)
    m.box(TEA, (0, 0, 1.3), (170, 76, 2.6), 1.6)
    m.block((0, 0, 14), (166, 75, 28))
    for side in SIDES:
        m.box(WOOD, (0, side*38, 4), (173, 3.6, 8), .7)
        m.box(WOOD, (side*85, 0, 4.1), (3.55, 74, 8.2), .85)
    for row in range(2):
        for i in range(4):
            x = 40*i-63+row*6+rng.uniform(-3, 3)
            y = -17+34*row+rng.uniform(-3, 3)
            m.turn(TEA, (x, y), [(1.8, 17), (4.3, 14), (7, 8)], 13)
            m.turn(JADE, (x, y), [(4, 6), (8, 7), (17, 4.6), (20, 1)], 10)
            size = rng.uniform(.8, 1.14)
            for n in range(11):
                t = n/10
                a = n*2.4+row*1.33+i+cos(i*row)+rng.uniform(-.39, .39)
                color = rng.choice((MOSS, DARK, LEAF) if n < 4 else (LEAF, JADE, APPLE))
                choy_leaf(m, color, (x, y, 4.45), a, size*(27-14*t)*rng.uniform(.91, 1.07),
                          size*(17+21*t)*rng.uniform(.87, 1.12), size*(12-6*t), 8*t**3)

    for i in range(5):
        x, y = i*40-80, 35
        h = 62+6*cos(i*2)
        m.turn(CANE, (x, y), [(0, 1.73), (h-.8, 1.32), (h, .88)], 8)
        for z in (38, 52):
            lashing(m, x, y, z)
        for z in (18+i, 42+i*2):
            m.turn(STRAW, (x, y), [(z-.8, 1.42), (z, 1.94), (z+1, 1.63)], 8)
    for z in (38, 52):
        m.line(CANE, [(-88, 33, z), (0, 33, z-.45), (88, 33, z)], (1.34, 1.32, 1.27), 7)
    m.block((0, 35, 42), (164, 6, 28))


def blossom(m, p, tilt, size, phase):
    """Two raised whorls around a warm eye. A collar under the petals cups the stem."""
    normal = (Z+tilt).normalized()
    right = normal.orthogonal().normalized()
    up = normal.cross(right)
    m.line(OLIVE, (p-normal*2.4, p), (.82, 1.7), 7)
    m.line(RIPE, (p-normal*.5, p+normal*.74, p+normal*1.2), (1.35, 1.63, .82), 8)
    for n, r, h in ((12, 4.85, .54), (9, 3.52, 1.63), (7, 2.5, 2.04)):
        for j in range(n):
            a = tau*j/n+phase+n
            d = (right*cos(a)+up*sin(a))*r*size
            s = (up*cos(a)-right*sin(a))*size
            end = p+d*(.96+.086*sin(j+phase))+normal*(h+.29*cos(3*j+phase))
            base = p+d*.2
            v = m.points([base, p+d*.63-s*.92+normal*(h+.17), end-s*.43,
                          end+s*.43, p+d*.63+s*.92+normal*h, p+d*.61+normal*(h+.61)])
            mat = GOLD if n == 12 else RIPE if n == 9 else HONEY
            for i in range(5):
                m.face(mat, (v[(i-1) % 5], v[i], v[5]))
            m.face(mat, [v[j] for j in (4, 3, 2, 1, 0)])


def foliage(m, rng, start, stop, count, size):
    """Alternating leaves growing along a thin green shoot."""
    for j in range(count):
        t = (j+.5)/count
        p = start.lerp(stop, t)
        a = 2.4*j+start.x+sin(start.y)
        spread = size*rng.uniform(.72, 1.12)
        d = direction(a)
        tip = p+spread*(d+Z*rng.uniform(-.18, .61))
        v = d.cross(-Z)*spread*rng.uniform(.16, .31)
        blade(m, rng.choice((LEAF, APPLE, DARK, MOSS)), p, tip, v, spread*.21)


def mums(m):
    rng = Random(137)
    # Planted directly on the soil, in a zigzag instead of a planter box.
    for k in range(5):
        start = Vector(((k-2)*20, -7+16*(k % 2), 1))
        m.turn(CAKE, start.xy, [(0, 9), (1.4, 10), (3.2, 6)], 9)
        heart = start+direction(k)*4+Z*24
        m.line(WOOD, (start, heart), (1.9, 1), 6)
        for j in range(4):
            d = direction(j*pi*.5+k*.73)
            mid = start.lerp(heart, .22+.19*j)
            fork = mid+d*rng.uniform(8, 16)+Z*rng.uniform(12, 24)
            m.line(MOSS, (mid, fork), (.98, .6), 6)
            foliage(m, rng, mid, fork, 7, 13)
            for side in SIDES:
                arm = d.lerp(Z.cross(d)*side, .48)
                head = fork+arm*rng.uniform(6, 18)+Z*rng.uniform(14, 24)
                m.line(LEAF, (fork, head), (.74, .38), 5)
                foliage(m, rng, fork, head, 7, 8.6)
                blossom(m, head, arm*rng.uniform(.25, 1.4), rng.uniform(.77, 1.31), j+k)
        for j in range(3):
            root = start.lerp(heart, .19)
            tip = start+direction(2.1*j+k)*rng.uniform(12, 21)+Z*rng.uniform(19, 31)
            m.line(DARK, (root, tip), (1.08, .47), 5)
            foliage(m, rng, root, tip, 11, 10.7)
            if j == 1:
                blossom(m, tip, direction(2.1*j+k), 1.15, k)
    m.block((0, 0, 15), (89, 29, 30))


def bottle_gourd(m, p, scale, mat):
    """Bulbous base, pinched waist and narrow neck, cut on one chart."""
    first = len(m.faces)
    contour = [(-31, 2.4), (-30, 5.4), (-27, 8), (-23, 8.7), (-19, 7.7),
               (-15, 4.1), (-12.5, 3.4), (-10, 5.1), (-7.4, 6.4), (-4.6, 5.4),
               (-1.4, 3.3), (0, 1.5)]
    m.turn(mat, p.xy, [(p.z+h*scale, r*scale) for h, r in contour], 14)
    a, b, c, d = mat[1]
    for j in range(len(contour)-1):
        for i in range(14):
            face = first+2+14*j+i
            m.smooth.add(face)
            m.uvs[face] = [(a+u*(c-a)/14, 1-b+contour[v][0]*(d-b)/31)
                           for u, v in ((i, j), (i+1, j), (i+1, j+1), (i, j+1))]
    m.turn(BUD, p.xy, [(p.z-1, 1.25), (p.z+.46, 1.49), (p.z+2.25, .61)], 7)


def trellis(m):
    """Two tangled rows of runners meet at the ridge of a lashed A-frame."""
    rng = Random(724)
    for i in range(4):
        x = -78+i*52
        for s in SIDES:
            m.turn(WOOD, (x, s*29), [(0, 2.8), (4, 2.73), (8, 2.4)], 8)
            m.line(CANE, [(x, s*29, 4), (x, s*14, 78), (x, -s*3, 158+i)],
                   (2.35, 1.9, 1.67), 8)
            for z in (37, 77, 99, 128):
                y = s*(29-(z-4)*.205)
                m.turn(STRAW, (x, y), [(z-.9, 2), (z, 2.56), (z+.8, 2.07)], 7)
            lashing(m, x, s*14, 78)
            m.block((x, s*21, 38), (5, 16, 76))
        lashing(m, x, 0, 146)
        m.block((x, 0, 117), (6, 25, 82))

    for y, z in ((-15, 78), (13, 78), (0, 146)):
        m.line(CANE, ((-91, y, z), (0, y-.34, z+.5), (91, y, z)), (2.03, 1.76, 2.1), 8)
        m.block((0, y, z), (181, 5, 5))
    # Train runners between the uprights along alternating crossbars.
    leaves = Random(657)
    for i in range(3):
        for j, (y, z) in enumerate(((-15, 78), (0, 146))):
            start = Vector((-78+i*52, y, z))
            path = [start+Vector((k*4, 3*sin(k*.87), 3*cos(k*.87))) for k in range(14)]
            m.line(LEAF, path, .82, 5)
            for k in range(1, 13, 2):
                d = direction(k*.87+j+i)
                q = path[k]+d*7+Z*4
                m.line(MOSS, (path[k], q), (.49, .22), 4)
                foliage(m, leaves, path[k], q, 4, 12)
            p = path[8]
            coil = [p+Vector((t*.54, (6-t*.2)*(cos(t*.62)-1), 1.6*t+4*sin(t*.62)))
                    for t in range(17)]
            m.line(APPLE, coil, .27, 4)
    # Each vine coils around a stave and then follows the tie at the top.
    for k in range(4):
        x = -78+k*52
        s = SIDES[k % 2]
        stem = [Vector((x+3*cos(t), s*(29-32*t/20)+3*sin(t), 2+t*7.25))
                for t in range(21)]
        m.turn(TEA, (x, s*29), [(0, 6.4), (2, 7.3), (4, 4)], 8)
        m.line(MOSS, stem, tuple(1.21-.035*t for t in range(21)), 5)
        sign = 1 if k < 2 else -1
        for j in range(2, 20):
            d = direction(j*2.4+k)
            p = stem[j]
            q = p+d*rng.uniform(7, 14)+Z*rng.uniform(-1, 9)
            m.line(LEAF, (p, q), (.57, .31), 4)
            for u in (-.83, 0, .83):
                vec = d*cos(u)+Z.cross(d)*sin(u)
                tip = q+vec*(12 if u else 17)+Z*rng.uniform(-7, 5)
                blade(m, rng.choice((DARK, LEAF, APPLE, JADE)), q.lerp(p, .055),
                      tip, Z.cross(vec)*6.4, 3.3)
        for j in (11, 20):
            z = 78 if j == 11 else 146
            base = stem[j]
            t = Vector((x+sign*(18+3*k), -22+7*s if j == 11 else -12*s, z-8))
            mid = Vector((x+sign*9, base.y-1, z+3))
            m.line(MOSS, (base, mid, t+Z*6, t+Z), (.8, .76, .58, .53), 6)
            bottle_gourd(m, t, rng.uniform(.7, 1.16), (OLIVE, APPLE, GOLD, LEAF)[(j+k) % 4])
        for j in (4, 9, 16):
            p = stem[j]
            tip = p+direction(j)*12+Z*4
            m.line(DARK, (p, tip), .53, 5)
            blossom(m, tip, direction(j), .62, k+j)


def herbs(m):
    """Bunching onions beside a trailing row of tiny paired kitchen leaves."""
    rng = Random(544)
    for j in range(7):
        x = -44+j*14.3
        y = rng.uniform(3, 13)
        m.turn(CAKE, (x, y), [(0, 7), (1.5, 8.5), (3, 6)], 9)
        for i in range(5):
            a = i*2.4+j
            pos = Vector((x, y, 1.5))+direction(a)*4
            m.turn(GLAZE, pos.xy, [(1, 1.24), (4, 2.1), (6.5, 1.2), (11, .99)], 7)
            for t in range(2):
                h = rng.uniform(27, 56)
                curve = direction(a+t*2.6)*rng.uniform(6, 19)
                path = [pos+Z*(6+h*u)+curve*(u**1.6) for u in (0, .23, .56, .85, 1)]
                start = len(m.vertices)
                m.line(rng.choice((LEAF, APPLE, DARK, JADE)), path, (1.1, .94, .82, .63, .11), 5)
                for index in range(25):
                    m.weights[start+index] = .11*(index//5)

    for k in range(5):
        root = Vector((k*19-41, -11+2*sin(k), 1.4))
        m.turn(CAKE, root.xy, [(0, 6), (1.7, 7.2), (3.5, 3.6)], 9)
        for j in range(6):
            d = direction(j*tau/6+k)
            fork = root+Z*rng.uniform(5, 12)+d*6
            tip = fork+d*rng.uniform(3, 12)+Z*rng.uniform(2, 14)
            m.line(WOOD, (root, fork, tip), (.83, .55, .26), 5)
            foliage(m, rng, root, fork, 4, 6.3)
            foliage(m, rng, fork, tip, 8, 7.5)
            if j == 0:
                blossom(m, tip, d*.5, .58, k)
    m.block((0, 0, 11), (89, 39, 22))


def cistern(m):
    """A deep water jar. The mouth rolls back in and two lugs carry the bamboo ladle."""
    slip = cell(3, 2)
    ash = crop(1230, 1260, 189, 304)
    # Stoneware wall and the unglazed foot. The return stays open beneath
    # the upper liquid line so the rim reads from the stair above.
    contour = [(0, 19.5), (1.5, 20), (2.2, 19), (5, 19.3), (12, 22.5),
               (27, 28.5), (42, 31), (51, 31.3), (59, 30), (64, 28),
               (68, 24.5), (69.7, 24), (71, 24.3), (73, 26.4), (74, 26.7),
               (75.5, 25.6), (75.5, 23.7), (74, 22.7), (69, 22.3),
               (66, 23.8), (59, 28.3), (50, 29.6), (37, 28.8), (24, 25.9), (10, 19.7),
               (6, 16.5)]
    n = 36
    begin = len(m.faces)
    m.turn(slip, (0, 0), contour, n)
    a, b, c, d = slip[1]
    run = [0.]
    for p, q in zip(contour, contour[1:]):
        run.append(run[-1]+dist(p, q))
    for j in range(len(contour)-1):
        for i in range(n):
            face = begin+2+j*n+i
            m.smooth.add(face)
            # Two half-turns, sharing a margin at each seam. Measure
            # along the rolled rim so its horizontal face has depth in UV.
            m.uvs[face] = [(c-abs(2*u/n-1)*(c-a), 1-d+run[v]*(d-b)/run[-1])
                           for u, v in ((i, j), (i+1, j), (i+1, j+1), (i, j+1))]
    for z, radius in ((3, 19.5), (52, 31.37), (55, 30.99), (70, 24.1)):
        hoop(m, ash, 0, 0, z, radius, .61, n)
    # Narrow slip trails on the shoulder underneath the lug band.
    for z in (41.9, 44.8):
        hoop(m, ash, 0, 0, z, 31.1, .36, n)
    m.turn(ash, (0, 0), [(6.1, 19.35), (7.1, 20.6), (7.8, 20.91), (8.5, 20.8)], n)
    # Glaze at the water line and the shallower lip of the scoop.
    m.turn(CELADON, (0, 0), [(59, 28.5), (59.34, 28.36)], 36)
    for s in SIDES:
        for x in (-6, 6):
            m.line(ash, [(s*26, x, 62), (s*29, x, 68),
                         (s*30, x, 74), (s*28, x, 78)], (2.8, 2.45, 2.21, 2), 9)
        m.line(ash, [(s*28, -6, 78), (s*28, 0, 77), (s*28, 6, 78)], 2.24, 10)
    m.line(WOOD, [(-39, 0, 81), (-19, 0, 79.8), (18, 0, 80.2), (35, 0, 81)],
           (2.1, 1.98, 1.91, 2.1), 12)
    for x in (-31, -23, 6, 24):
        m.line(CORD, ((x-1, 0, 80.5), (x, 0, 80.5), (x+1, 0, 80.5)), (2.1, 2.53, 2.08), 10)
    m.turn(CANE, (-9, 0), [(68, 3.4), (69, 5.3), (73, 7.7), (76, 8.6), (81, 8.6),
                            (81.5, 8), (81, 7.5), (76, 7.4), (73, 6.3), (70, 3.9)], 16)
    m.block((0, 0, 8), (41, 41, 16))
    m.block((0, 0, 46), (54, 54, 60))


def craft(m):
    if m.row['category'] == 'Persimmon':
        tree(m)
    elif m.row['category'] == 'Orchard':
        (choy, mums, trellis, herbs, cistern,)[m.shape](m)
    elif m.row['category'] == 'Harvest':
        from .harvest import harvest
        harvest(m)
    else:
        raise ValueError(m.row['id'])
