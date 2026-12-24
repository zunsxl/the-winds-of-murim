"""Tools and cloth for the weaver and the draper on the D5 middle terrace.

Centimetres, facing -Y. The two houses share an indigo-and-gold border.
The draper unwraps the lengths made on the loom across the lane.
"""
from math import cos, dist, pi, sin, tau

from build_shuangjin_details import BRASS, DISK, IRON, WOOD, region

SIDE = (-1, 1)
DENIM, LINEN, SAGE, MADDER = 4, 5, 6, 7
LEAF, FLOWER, CLOUD, PEONY = 8, 9, 10, 11
BORDER, STRIPE, INDIGO = 12, 14, 15


def _cloth(m, x, width, path, tile, thickness=.58):
    """A bound length, following a YZ section around rails and rollers.

    Thread direction follows the length of the piece through every turn.
    Both faces share a continuous island. Keep the selvedge and the end
    faces on their own projections so they have a nonzero UV area.
    """
    rings, run = [], [0.]
    for i, (y, z) in enumerate(path):
        if i:
            run.append(run[-1]+dist(path[i-1], (y, z)))
        a, b = path[max(0, i-1)], path[min(i+1, len(path)-1)]
        q = thickness*.5/dist(a, b)
        dy, dz = (b[1]-a[1])*q, (a[0]-b[0])*q
        rings.append([(x+u*width*.5, y+v*dy, z+v*dz)
                      for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    start, first = len(m.faces), len(m.verts)
    m.loft(rings, tile)
    l, t, r, b = region(tile)
    pad = .01
    for i in range(len(path)-1):
        for side in (0, 2):
            for face in (0, 1):
                key = start+8*i+2*side+face
                coords = []
                for n in m.faces[key]:
                    j, edge = divmod(n-first, 4)
                    u = r-pad if edge in (1, 2) else l+pad
                    v = 1-t-pad-(b-t-2*pad)*run[j]/run[-1]
                    if tile == BORDER:
                        # This one woven ribbon spans two cells horizontally.
                        u = .012+.476*run[j]/run[-1]
                        v = .204 if edge in (1, 2) else .046
                    coords.append((u, v))
                m.face_uvs[key] = coords


def _rail(m, a, b, width, depth, tile=WOOD):
    """A square-ended bar between mortises, with four planed arrises."""
    from mathutils import Vector
    axis = (Vector(b)-Vector(a)).normalized()
    ref = Vector((1, 0, 0)) if abs(axis.x) < .9 else Vector((0, 1, 0))
    v = axis.cross(ref).normalized()
    u = v.cross(axis)
    e = min(width*.18, depth*.18, .45)
    x, y = width*.5, depth*.5
    edge = ((-x+e, -y), (x-e, -y), (x, -y+e), (x, y-e),
            (x-e, y), (-x+e, y), (-x, y-e), (-x, -y+e))
    m.loft([[tuple(Vector(p)+i*u+j*v) for i, j in edge] for p in (a, b)], tile)


def _axle(m, y, z, width, radius, tile=WOOD, *, x=0., sides=16):
    m.cord([(x-width/2, y, z), (x+width/2, y, z)], radius, tile, sides)


def _bobbin(m, x, y, z, r, h, tile):
    """A bored wooden spool with a bulging crown of thread between the rims."""
    section = [(.9, 0), (1, .025), (1, .094), (.8, .105),
               (.43, .12), (.43, .88), (.81, .89), (1, .905),
               (1, .977), (.91, 1), (.23, 1), (.23, .7)]
    m.spin((x, y, z), (2*r, 2*r, h), section, WOOD, 16)
    thread = [(.39, .1), (.78, .116), (.9, .25), (.84, .48),
              (.88, .72), (.78, .867), (.38, .9)]
    m.spin((x, y, z), (2*r, 2*r, h), thread, tile, 16)
    for i, (level, radius) in enumerate(((.23, .89), (.48, .84), (.72, .87))):
        path = [(x+r*radius*cos(tau*j/16), y+r*radius*sin(tau*j/16),
                 z+h*(level+.037*j/16+.015*sin(i*tau/3+tau*j/16)))
                for j in range(17)]
        m.cord(path, min(.18, r*.04), tile if i != 1 else LINEN, 5)


def _shuttle(m, x, y, z):
    """Open boat shuttle, central quill of red thread and iron spindle."""
    for side in SIDE:
        half = side*3.45
        _rail(m, (x-13, y+half, z+1.4), (x+13, y+half, z+1.4), 1.15, 2.65)
        for hand in SIDE:
            _rail(m, (x+hand*12.45, y+half, z+1.45),
                  (x+hand*20.6, y, z+2.5), 1.1, 2.5)
        m.block((x+side*13, y, z+.41), (3.15, 6.7, 2.21), WOOD, .3)
        _axle(m, y, z+1.72, 1.06, 2.24, BRASS, x=x+side*9, sides=9)
    _axle(m, y, z+1.72, 26, .72, IRON, x=x, sides=9)
    _axle(m, y, z+1.72, 17.45, 1.91, MADDER, x=x, sides=12)


def _loom(m):
    """Two treadles open the shed between two shafts. Beat from the front."""
    # Sled feet, rising cheeks, overhead rail and stretcher tenons.
    for side in SIDE:
        x = side*57
        m.block((x, 0, 0), (11, 158, 9), WOOD, .96)
        m.block((x, 4, 8), (8, 108, 5), WOOD, .48)
        for y, top in ((-59, 98), (55, 110), (7, 173)):
            m.block((x, y, 7), (9, 10, top-7), WOOD, .72)
            m.block((x, y, top-2), (10.4, 11.4, 3), WOOD, .62)
            _axle(m, y, 12, 12, 1.6, BRASS, x=x, sides=8)
        m.block((side*52, 3, 39), (5, 128, 8), WOOD, .76)
        m.block((side*52, 3, 73), (5, 131, 6), WOOD, .56)
        _rail(m, (x, 68, 7), (x, 7, 65), 7, 6)
        _rail(m, (x, -52, 76), (x, 7, 149), 7, 7)
        _rail(m, (x, 53, 100), (x, 7, 151), 6, 6)
        m.block((x, -10, 161), (8, 81, 8), WOOD, .61)
        m.block((x, -2, 155), (7, 39, 7), WOOD, .54)
        for y, z in ((7, 143), (7, 165), (55, 98), (-59, 91)):
            _axle(m, y, z, 12.4, 1.44, BRASS, x=x, sides=8)
        m.hulls.extend([((x, 0, 0), (11, 158, 9)),
                        ((x, 7, 9), (9, 10, 162)),
                        ((x, -59, 9), (9, 10, 89)),
                        ((x, 55, 9), (9, 10, 101)),
                        ((x, -10, 161), (8, 81, 8))])
    for y, z in ((-59, 38), (55, 21), (7, 167)):
        m.block((0, y, z), (134, 7, 7), WOOD, .64)
        for side in SIDE:
            m.block((side*64, y, z-1.7), (2.4, 3.1, 10.4), WOOD, .3)
    m.block((0, 7, 173), (148, 8, 5), WOOD, .64)
    # The rear warp beam, the breast beam and the take-up roller.
    for y, z, r, fill in ((55, 86, 9, LINEN), (-59, 83, 5, WOOD), (-59, 54, 7, INDIGO)):
        _axle(m, y, z, 134, 3.2)
        _axle(m, y, z, 92, r, fill, sides=24)
        for side in SIDE:
            _axle(m, y, z, 2.5, r+1.4, WOOD, x=side*47)
            _axle(m, y, z, 4, 4.4, BRASS, x=side*62.4)
    for i in range(14):
        a = tau*i/14
        _rail(m, (68, -59+cos(a)*4, 54+sin(a)*4),
              (68, -59+cos(a)*12, 54+sin(a)*12), 3.8, 2.15)
    _axle(m, -59, 54, 4., 8.5, WOOD, x=68)
    _axle(m, -59, 54, 6, 3.3, BRASS, x=69)
    _rail(m, (64, -58, 73), (68, -52, 61), 2.4, 4, IRON)
    # The reed hangs from a swinging bearer. A thin bar and yellow
    # cords carry each harness from the upper crosspiece.
    for y, z in ((-25, 161), (1, 165), (18, 165)):
        _axle(m, y, z, 126, 2.2)
    for side in SIDE:
        _rail(m, (side*47, -25, 162), (side*47, -18, 74), 3.1, 4)
    for z in (76, 108):
        m.block((0, -20, z), (102, 5, 4), WOOD, .46)
    for i in range(50):
        x = (i-24.5)*1.72
        _rail(m, (x, -20, 79), (x, -20, 109), .5, 1.15)
    for i, y in enumerate((1, 18)):
        h = 100-i*14
        for z in (h-22, h+22):
            m.block((0, y, z), (96, 2.3, 3), WOOD, .31)
        for side in SIDE:
            x = side*41
            m.cord([(x, y, h+24), (x, y-2.35, 165),
                    (x, y, 167), (x, y+2.35, 165), (x, y, h+23)], .54, STRIPE, 6)
        # Thread odd and even ends through separate sets of eyes.
        for j in range(i, 49, 2):
            x = (j-24)*1.72
            eye = 98 if not i else 87
            m.cord([(x, y, h-21), (x, y, eye-2), (x-.69, y, eye-1),
                    (x-.69, y, eye+1), (x, y, eye+2), (x, y, h+23)], .16, LINEN, 5)
            m.cord([(x, y, eye-2), (x+.69, y, eye-1), (x+.69, y, eye+1),
                    (x, y, eye+2)], .16, LINEN, 5)
        # Treadles share a rear pin. Each one pulls a different harness.
        x = (2*i-1)*13
        dz = 14-i*6
        _rail(m, (x, 44, 19), (x, -75, dz), 7.8, 4.2)
        m.cord([(x, y, 16), (x, y, h-21)], .7, LINEN, 6)
    _axle(m, 42, 19, 118, 2.4, IRON)
    # Threads separate into two planes, then come together at the fell.
    for i in range(49):
        x = (i-24)*1.72
        m.cord([(x, 55, 94.5), (x, 18, 94-(i%2)*7),
                (x, 1, 98-(i%2)*10), (x, -20, 91),
                (x, -37, 88.3)], .235, LINEN if 3 <= i <= 45 else DENIM, 5)
    path = [(-36, 88.35), (-59, 88.35), (-62.8, 86.8), (-64.5, 83),
            (-66, 57), (-65.5, 51), (-63.2, 48.3), (-59, 47), (-54, 49)]
    _cloth(m, 0, 67, path, CLOUD)
    for side in SIDE:
        _cloth(m, side*37.5, 8.25, path, BORDER, .71)
        _cloth(m, side*41.94, 1.12, path, LINEN)
    _shuttle(m, -9, -44, 88.55)
    m.hulls.extend([((0, 7, 164), (146, 8, 14)), ((0, 0, 74), (112, 124, 23)),
                    ((0, -59, 38), (111, 14, 35)), ((0, 6, 62), (92, 22, 62)),
                    ((0, -20, 101), (100, 5, 11)), ((0, -13, 9), (38, 116, 12)),
                    ((66, -59, 43), (8, 23, 22))])



def _felloe(m, x, y, z, section, tile, sides=48):
    """A grooved wheel or ring on a Y-axis hub; (radius, offset) in cm."""
    m.loft([[(x+cos(a)*r, y+t, z+sin(a)*r) for r, t in section]
            for a in (tau*i/sides for i in range(sides))], tile, closed=True)


def _wheel(m):
    """Wheel with a belt running on the common tangents of the two sheaves."""
    from math import acos, atan2
    x, y, z, radius = -11, 1, 69, 41.
    sx, sz, small = 39, 32, 4.8
    for s in SIDE:
        # The trestle cheeks and spindle posts straddle the belt.
        m.block((s*41, 0, 0), (13, 56, 6), WOOD, .82)
        m.block((s*41, 0, 5), (11, 46, 4.3), WOOD, .7)
        m.block((0, s*11, 7), (102, 7, 6), WOOD, .62)
        t = y+10*s
        for cx, h, w in ((x, z, 7), (sx, sz, 5)):
            m.block((cx, t, 10), (w, 5, h-6), WOOD, .66)
            m.block((cx, t, h+2), (w+2, 6, 3.8), WOOD, .48)
            m.block((cx, t, h-7), (w+1, 5.5, 2), WOOD, .26)
            m.hulls.append(((cx, t, 11), (w, 5, h-6)))
        _rail(m, (x, t, 43), (-41, t, 12), 5, 4.4)
        _rail(m, (x, t, 33), (12, t, 12), 5, 4.4)
        _rail(m, (sx, t, 26), (25, t, 12), 4.2, 3.7)
        for cx, h in ((x, z), (sx, sz)):
            m.cord([(cx, t, h), (cx, t+s*4.5, h)], 2.7, BRASS, 14)
        m.hulls.extend([((s*41, 0, 0), (13, 56, 7)), ((0, s*11, 7), (102, 7, 6))])
    profile = [(37, -2.45), (37.8, -3.3), (41.5, -3.3), (42, -2.6),
               (42, -1.15), (40.5, -.52), (40.5, .52), (42, 1.15),
               (42, 2.6), (41.5, 3.3), (37.8, 3.3), (37, 2.45)]
    _felloe(m, x, y, z, profile, WOOD, 64)
    for s in SIDE:
        _felloe(m, x, y+s*3.3, z, [(38, -.2), (38.72, -.2),
                                   (38.72, .2), (38, .2)], BRASS, 64)
    for i in range(12):
        a = i*tau/12+pi/24

        def radial(r, offset=0.):
            return (x+r*cos(a), y+offset, z+r*sin(a))

        _rail(m, radial(4), radial(38), 3.3, 2.7)
        for r in (7, 32):
            _rail(m, radial(r), radial(r+4), 4.6, 3.7)
        m.cord([radial(39.6, -3.56), radial(39.6, 3.55)], .77, BRASS, 8)
    m.cord([(x, -18, z), (x, 17, z)], 2., IRON, 14)
    m.cord([(x, -5.7, z), (x, 7.7, z)], 6., WOOD, 20)
    for s in SIDE:
        m.cord([(x, y+5.3*s, z), (x, y+6.6*s, z)], 6.3, BRASS, 20)
    # Worn knob on the flattened crank, opposite the winding spindle.
    _rail(m, (x, -16, z), (x-13, -16, z+12), 3.4, 4.4, IRON)
    m.cord([(x-13, -28, z+12), (x-13, -14, z+12)], 1.14, BRASS, 12)
    m.cord([(x-13, -27, z+12), (x-13, -18.1, z+12)], 2.26, WOOD, 16)
    _felloe(m, sx, y, sz, [(1.5, -2.5), (5.65, -2.5), (5.65, -1.21),
                            (4.22, -.52), (4.22, .52), (5.65, 1.21),
                            (5.65, 2.5), (1.5, 2.5)], WOOD, 28)
    m.cord([(sx, -27, sz), (sx, 18, sz)], 1.57, IRON, 12)
    tilt = atan2(sz-z, sx-x)
    sweep = acos((radius-small)/dist((x, z), (sx, sz)))
    start, stop = tilt+sweep, tilt-sweep+tau
    band = [(x+radius*cos(a), y, z+radius*sin(a))
            for a in (start+(stop-start)*i/46 for i in range(47))]
    band.extend((sx+small*cos(a), y, sz+small*sin(a))
                for a in (stop+2*sweep*i/12 for i in range(13)))
    m.cord([*band, band[0]], .62, LINEN, 8)
    base = len(m.verts)
    _bobbin(m, 0, 0, 0, 5.4, 13, MADDER)
    m.verts[base:] = [(sx+u, -13.5-w, sz+v) for u, v, w in m.verts[base:]]
    m.hulls.extend([((x, y, 42), (69, 7, 54)), ((x, y, 96), (46, 7, 11)),
                    ((x, y, 31), (46, 7, 11)), ((x-6, -17.5, z-1), (17, 5, 15)),
                    ((x-13, -22, z+10), (4.2, 11, 4.2)), ((sx, -5, sz-5), (10, 41, 10))])


def _spools(m):
    """A small handled carrier. Four full bobbins behind three in use."""
    m.block((0, 0, 0), (54, 30, 2.1), WOOD, .42)
    for s in SIDE:
        m.block((0, s*14.6, 1), (53, 1.8, 6), WOOD, .29)
        x = s*26.8
        m.block((x, 0, .7), (2.4, 30, 7.3), WOOD, .38)
        for t in SIDE:
            m.block((x, t*10.8, 7), (2.4, 8.4, 5), WOOD, .37)
            _rail(m, (x, t*12, 11), (x, t*6, 14.5), 2.5, 3)
            for z in (2.4, 6.1):
                _axle(m, t*13.65, z, 1.7, .59, BRASS, x=x+s*.75, sides=8)
        m.block((x, 0, 13), (2.4, 13, 3), WOOD, .39)
        m.cord([(x, -4, 14.5), (x, 4, 14.5)], 1.72, STRIPE, 12)
    for i, tile in enumerate((DENIM, SAGE, MADDER, LINEN)):
        _bobbin(m, (i-1.5)*12.5, 6.7, 2.08, 5.84, 25+i%2*1.9, tile)
    for x, r, h, tile in ((-17.5, 6.45, 17.6, SAGE), (-2, 6.1, 20.5, MADDER),
                          (14, 6.54, 14.3, DENIM)):
        _bobbin(m, x, -6.68, 2.08, r, h, tile)
    m.cord([(-2, -11.8, 15), (1, -12.6, 14), (5, -12, 10), (6, -10, 3),
            (6.5, -7.4, 2.29), (6.8, -3.1, 2.2), (8.6, -.9, 2.2),
            (10.75, -.5, 2.2)], .21, MADDER, 6)
    m.hulls.extend([((0, 0, 0), (56, 30, 8)), ((0, 6.7, 8), (48, 12, 20)),
                    ((-2, -6.6, 8), (43, 12, 11))])


def _swift(m):
    """Six folding arms on a turned post. A red hank is being reeled off."""
    m.block((0, 0, 0), (71, 9, 4), WOOD, .5)
    for s in SIDE:
        m.block((s*23, 0, 0), (8, 35, 4.4), WOOD, .58)
        for t in SIDE:
            m.spin((s*23, t*12, 4.25), (3.3, 3.3, .71), DISK, BRASS, 12)
        _rail(m, (s*18, 0, 3), (s*2.2, 0, 13.7), 4.6, 4.8)
        m.hulls.append(((s*23, 0, 0), (8, 35, 4.4)))
    m.spin((0, 0, 2), (16, 16, 70),
           [(.98, 0), (1, .03), (.95, .1), (.58, .16), (.58, .21),
            (.29, .23), (.29, .91), (.36, .94), (.25, .955), (.45, .98), (.25, 1)],
           WOOD, 20)
    for z in (18, 63):
        m.spin((0, 0, z-3.6), (12, 12, 7.2),
               [(.78, 0), (1, .1), (.94, .32), (.94, .68), (1, .9), (.78, 1)], BRASS, 16)
    _axle(m, 0, 68, 16, .94)
    for i in range(6):
        a = tau*i/6

        def point(r, shift, z):
            return (r*cos(a)-shift*sin(a), r*sin(a)+shift*cos(a), z)

        for s in SIDE:
            _rail(m, point(4, s*.9, 40.5-s*22.5), point(29.4, s*.9, 40.5+s*22.5),
                  1.76, 1.58)
            m.cord([point(29, -2.5, 40.5+s*22.3), point(29, 2.5, 40.5+s*22.3)],
                   1.21, WOOD, 10)
        m.cord([point(16.7, -2.4, 40.5), point(16.7, 2.4, 40.5)], .88, BRASS, 10)
        m.cord([point(29, 0, 63), point(30, 0, 51), point(30, 0, 28),
                point(29, 0, 18)], .81, LINEN)
    # One continuous, slightly slack winding over the tips of the frame.
    yarn = []
    for j in range(19):
        for i in range(6):
            a = tau*i/6
            r = 30.54+.22*cos(1.7*j)
            z = 30+.98*(j+i/6)+.53*cos(a+j*.47)
            yarn.extend([(r*cos(a), r*sin(a), z),
                         (.866*r*cos(a+pi/6), .866*r*sin(a+pi/6), z-.72+.25*sin(i+j))])
    m.cord(yarn, .57, MADDER, 6)
    for i in (0, 2, 4):
        a = tau*i/6
        for offset in (-.41, .41):
            m.cord([((30.22+r)*cos(a)-offset*sin(a), (30.22+r)*sin(a)+offset*cos(a), z)
                    for r, z in ((-1.4, 28), (-1.4, 51), (1.5, 51), (1.5, 28), (-1.4, 28))],
                   .36, LINEN, 6)
    _bobbin(m, 31.4, 0, 3.94, 3.85, 17, MADDER)
    m.cord([yarn[-1], (30.71, -.2, 48.25), (33.6, -1.1, 35),
            (34.5, -1, 18.5), (33, -2.55, 12)], .21, MADDER, 6)
    m.hulls.extend([((0, 0, 0), (71, 9, 4)), ((0, 0, 4), (9.1, 9.1, 65)),
                    ((0, 0, 29), (52, 50, 20)), ((31.4, 0, 4), (7, 7, 16))])


def _hank(m, x, top, drop, tile, index):
    """Soft loop over a round bar, with two ties and loose ends."""
    bottom = top-drop
    tilt = 1.25*cos(index*2.)
    for j in range(5):
        path = []
        for side in SIDE:
            # Half circles meet two gently twisting runs of thread.
            a = (0 if side < 0 else pi)
            r = 5.64 if side < 0 else 6.35
            z = top if side < 0 else bottom+cos(j)*1.8
            for v in range(8):
                t = a+pi*v/7
                path.append((x+(j-2)*2.6+(tilt if side > 0 else 0), r*cos(t), z+r*sin(t)))
            for v in range(1, 8):
                k = (v if side < 0 else 8-v)/8.
                # Pinch the yarn below each tie, but let it separate at the foot.
                pinch = sin(k*pi*2)**6
                bend = index+3*k
                spread = (j-2)*2.6
                u = spread*(1-.13*pinch)*cos(.46*sin(k*tau))
                y = side*(5.7+k*.65-2.4*pinch)+.84*sin(bend+j)
                path.append((x+u+tilt*k, y, top-k*drop))
        m.cord([*path, path[0]], 2.85, tile, 7)
    for k in (.25, .75):
        q, z = x+tilt*k, top-k*drop
        tie = MADDER if tile == LINEN else LINEN
        # Follow the rounded corners of the gathered yarn, including
        # the outside strands, so the binding reads across the full hank.
        for a, b, h, r in ((7.62, 7.61, 0, .76), (7.86, 7.77, 1.18, .64)):
            path = []
            for i in range(16):
                c, s = cos(tau*i/16), sin(tau*i/16)
                path.append((q+a*c*(1+.42*s*s), b*s*(1+.42*c*c), z+h))
            m.cord([*path, path[0]], r, tie, 6)
        m.cord([(q, -7.5, z+1), (q-.43, -8, z), (q-1.5, -9.74, z-6.7)],
               .42, tie, 6)
        m.cord([(q, -7.57, z+1), (q+.26, -8.4, z), (q+2.2, -9.3, z-4.2)],
               .42, tie, 6)


def _hanks(m):
    """A self-standing dye rail on paired feet. Clear the stair balusters."""
    for s in SIDE:
        x = s*52
        m.block((x, 0, 0), (11, 45, 6.5), WOOD, .72)
        m.block((x, 0, 5), (9, 37, 3), WOOD, .43)
        m.block((x, 0, 7), (6, 9, 170), WOOD, .64)
        for t in SIDE:
            _rail(m, (x, t*17, 7), (x, t*2, 39), 5, 4)
        m.block((x, 0, 174), (8, 11, 4), WOOD, .5)
        m.block((x, 0, 178), (6, 8, 4), WOOD, .35)
        m.block((x, 0, 181.7), (7.5, 10, 1.3), BRASS, .33)
        _axle(m, 0, 161, 4, 4.55, BRASS, x=s*56)
        _axle(m, 0, 25, 11, 1.75, BRASS, x=x, sides=8)
        m.hulls.extend([((x, 0, 0), (11, 45, 6)), ((x, 0, 6), (6, 9, 175))])
    m.block((0, 0, 22), (113, 5, 7), WOOD, .6)
    _axle(m, 0, 161, 122, 3.25)
    for i, (tone, length) in enumerate(((DENIM, 88), (SAGE, 101), (LINEN, 91),
                                         (MADDER, 75), (DENIM, 98))):
        _hank(m, (i-2)*19.2, 161, length, tone, i)
    m.hulls.extend([((0, 0, 22), (103, 5, 7)), ((0, 0, 158), (122, 6, 6)),
                    ((0, 0, 66), (92, 15, 102))])


def _wool(m, x, y, z, radius, tile, tilt):
    """A yarn ball with bands winding along two skew axes."""
    curve = [(cos(a), .5+.5*sin(a)) for a in (i*pi/12 for i in range(-5, 6))]
    m.spin((x, y, z-radius), (2*radius,)*3, curve, tile, 16)
    for k in range(5):
        a = tilt if k < 3 else tilt+1.13
        b = .16*(k-1 if k < 3 else k-3.4)
        path = []
        for i in range(17):
            t = tau*i/16
            dx = cos(t)*cos(b)
            dy = sin(t)*cos(b)
            path.append((x+radius*(dx*cos(a)-sin(b)*sin(a)),
                         y+radius*(dx*sin(a)+sin(b)*cos(a)), z+radius*dy))
        m.cord(path, .47, tile, 6)


def _skeins(m):
    """A willow carrier. Alternate each course over and under the stakes."""
    m.spin((0, 0, 0), (49, 42, 3.5), DISK, WOOD, 32)
    for i in range(32):
        a = i*tau/32
        m.cord([(r*cos(a), (r-3)*sin(a), z) for r, z in ((23, 1), (28, 12), (31, 32))],
               .99, WOOD, 6)
    for j in range(8):
        rings = []
        for i in range(64):
            a = i*tau/64
            row = []
            for dz, offset in ((-1.51, -.31), (1.51, -.31), (1.51, .31), (-1.51, .31)):
                z = 4+j*3.45+dz
                r = min(23+(z-1)*5/11, 28+(z-12)*3/20)
                r += offset+.95*cos(i*pi/2+j*pi)
                row.append((r*cos(a), (r-3)*sin(a), z))
            rings.append(row)
        m.loft(rings, WOOD, closed=True)
    for r, z in ((24, 2.7), (30.5, 30.2), (31, 32.5)):
        m.cord([(r*cos(a), (r-3)*sin(a), z) for a in (i*tau/40 for i in range(41))],
               1.47, WOOD, 8)
    # A cloth lining keeps the yarn clear of the willow ends.
    m.spin((0, 0, 3), (56, 50, 24), [(.73, 0), (.91, .39), (1, .93), (.83, 1)], LINEN, 32)
    for s in SIDE:
        x = 29*s
        m.cord([(x, -9, 31), (x, -9.6, 36), (x, -6.5, 40),
                (x, 6.5, 40), (x, 9.6, 36), (x, 9, 31)], 1.34, WOOD, 8)
        for t in SIDE:
            m.spin((x, t*9.3, 33), (3.3, 3.3, 2), DISK, BRASS, 10)
    for x, y, z, r, dye, tilt in ((-17.5, 5.5, 33, 10.58, MADDER, .8),
                                   (17.5, 5, 34, 10.7, SAGE, 1.7),
                                   (-10.2, -12, 32, 10, LINEN, -.84),
                                   (10.4, -12, 33.5, 10.4, DENIM, .11),
                                   (0, 11.4, 36, 11.2, LINEN, -.47)):
        _wool(m, x, y, z, r, dye, tilt)
    m.cord([(12, -20, 39), (10, -22, 38), (7, -26.4, 34.7), (6, -29, 33.8),
            (4, -29.83, 31), (3, -29.8, 27), (4, -29.6, 21)], .46, DENIM, 6)
    m.hulls.extend([((0, 0, 0), (40, 35, 11)), ((0, 0, 11), (51, 43, 27)),
                    ((0, 0, 38), (37, 29, 7))])


def make_article(m):
    makers = (_loom, _wheel, _spools, _swift, _hanks, _skeins)
    makers[int(m.row['id'][-2:])-1](m)
