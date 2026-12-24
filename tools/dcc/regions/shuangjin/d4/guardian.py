"""Carved guardian of the Martial Hall, CONN_D4_052. All dimensions in cm.

The recessed wall limits both the back of the mane and its overhang. Work
in the original stone block with the long axis along Y. Turn only the head
toward the arch and keep the upper walk behind the sculpture open.
"""
from math import cos, pi, sin, tau

from mathutils import Vector

from build_shuangjin_connectives import BRASS, PLAIN, SCROLL, STONE
from build_shuangjin_world_infra import BRONZE


SIDES = (-1, 1)
# Single, unjointed areas of grey stone in T_SJ_ConnectiveStone.
SLATE = STONE, (.715, .554, .918, .645)
DARK = STONE, (.068, .547, .254, .641)


def _circle(count):
    return (j*tau/count for j in range(count))


def _turned(m, sections, sides=20, mat=PLAIN, relief=None):
    """Closed horizontal sections. The end cuts stay flat."""
    rings = []
    for z, x, y, a, b in sections:
        ring = []
        for u in _circle(sides):
            k = relief(z, u) if relief else 1
            ring.append((x+a*k*cos(u), y+b*k*sin(u), z))
        rings.append(ring)
    start = len(m.faces)
    m.loft(rings, mat)
    m.smooth_ranges.append((start+2, len(m.faces)))


def _oval(m, center, radii, sides=16, rows=9, mat=PLAIN):
    x, y, z = center
    a, b, c = radii
    levels = ((j/rows-.5)*(pi-.18) for j in range(rows+1))
    _turned(m, [(z+c*sin(v), x, y, a*cos(v), b*cos(v)) for v in levels], sides, mat)


def _ribbon(m, points, mat=PLAIN, sides=9, steps=3):
    """Sweep a cut with a variable radius through the given stations."""
    vals = list(map(Vector, points))
    head = len(m.faces)
    path = []
    for j, (b, c) in enumerate(zip(vals, vals[1:])):
        a, d = vals[max(0, j-1)], vals[min(len(vals)-1, j+2)]
        for i in range(steps):
            u = i/steps
            xyz = b + .5*u*((c-a) + u*((2*a-5*b+4*c-d) + u*(3*(b-c)+d-a)))
            path.append((*xyz[:3], b.w+(c.w-b.w)*u))
    path.append(points[-1])
    # Stay inside the bend radius. In a returning cut the inside edges of
    # two thick consecutive sections can otherwise cross and fold the skin.
    spine = [Vector(p[:3]) for p in path]
    tangent = [(spine[min(i+1, len(path)-1)] - spine[max(i-1, 0)]).normalized()
               for i in range(len(path))]
    radii = [p[3] for p in path]
    for i, (a, b) in enumerate(zip(tangent, tangent[1:])):
        bend = (a-b).length
        if bend > .001:
            cap = .79 * (spine[i+1]-spine[i]).length / bend
            radii[i] = min(radii[i], cap)
            radii[i+1] = min(radii[i+1], cap)
    # Do not leave an abrupt shoulder where a tight cut opens out again.
    for order in (range(len(path)-1), range(len(path)-2, -1, -1)):
        for i in order:
            step = .66 * (spine[i+1]-spine[i]).length
            radii[i] = min(radii[i], radii[i+1]+step)
            radii[i+1] = min(radii[i+1], radii[i]+step)
    m.tube(mat, spine, radii, sides)
    m.smooth_ranges.append((head+2, len(m.faces)))


def _eyelet(m, center, normal, across, radii, mat=PLAIN, sides=16):
    """Revolve axial depth and radius pairs about an inset centreline."""
    origin, n = Vector(center), Vector(normal).normalized()
    v = n.cross(Vector(across)).normalized()
    u = v.cross(n)
    rings = [[origin + n*z + r*(cos(a)*u + sin(a)*v) for a in _circle(sides)]
             for z, r in radii]
    start = len(m.faces)
    m.loft(rings, mat)
    m.smooth_ranges.append((start+2, len(m.faces)))


def _stone_uv(m, start):
    """Project adjacent cuts at one scale inside the plain stone band.

    Per-face centring repeats a dark spot at each step of a spiral. Use a
    common world origin for all faces with the same projection, including
    neighbouring curls, and move the chart only at a change of slope.
    """
    offset = sum(len(f) for f in m.faces[:start])
    cuts = {i-2: j for i, j in m.smooth_ranges}
    for i in range(start, len(m.faces)):
        if i in cuts:
            cloud = [m.verts[k] for face in m.faces[i:cuts[i]] for k in face]
            low, high = (Vector(tuple(fn(a) for a in zip(*cloud))) for fn in (min, max))
            center = (low+high)*.5
            size = max(high-low)
            scale = min(.0047, .194/size)
        ids = m.faces[i]
        if m.indices[i] == 0 and .51 <= m.uvs[offset][1] <= .741:
            points = [m.verts[k] for k in ids]
            n = (points[1]-points[0]).cross(points[2]-points[0])
            axis = max(range(3), key=lambda j: abs(n[j]))
            a, b = ((1, 2), (2, 0), (0, 1))[axis]
            u = scale if n[axis] > 0 else -scale
            anchor = .5 + center[a]*.00235
            m.uvs[offset:offset+len(ids)] = [
                (anchor+(p[a]-center[a])*u, .625+(p[b]-center[b])*scale)
                for p in points]
        offset += len(ids)


def _pedestal(m):
    # Stock rectangular foot and body collision, with the original bearing
    # plane on the walk at Z 822. The torus mouldings stand above the cove.
    m.block((0, 0, 13), (100, 145, 26))
    m.block((0, 0, 165*.47), (68, 145*.72, 165*.85))
    rings = []
    for z, inset in ((0, 2), (1.2, .5), (2, 0), (5, 0), (6, .9),
                     (6.8, 2.4), (8, 2.4), (9, 4.8), (10.5, 6),
                     (16, 6), (17, 5.5), (19, 3.1), (19.5, 1.4),
                     (21, .4), (24.5, .4), (26, 1.9)):
        a, b, s = 50-inset, 72.5-inset, 3.4
        rings.append([(-a+s, -b, z), (a-s, -b, z), (a, -b+s, z), (a, b-s, z),
                      (a-s, b, z), (-a+s, b, z), (-a, b-s, z), (-a, -b+s, z)])
    m.loft(rings, PLAIN)
    # Two relieved panels along the end, three along the side. Read the
    # full wave between the two rules of the atlas, upright on every face.
    for s in SIDES:
        for axis, count in ((0, 2), (1, 3)):
            for i in range(count):
                along = (i-(count-1)/2)*40
                center = (along, s*65.7, 13.34) if axis == 0 else (s*43.2, along, 13.34)
                size = (39.8, 4.7, 7.45) if axis == 0 else (4.7, 39.8, 7.45)
                first, uv = len(m.faces), len(m.uvs)
                m.box(SCROLL, center, size, .55)
                for ids in m.faces[first:]:
                    pts = [m.verts[k] for k in ids]
                    if all(s*(p[1-axis]-center[1-axis]) > 2.3 for p in pts):
                        direction = s if axis else -s
                        m.uvs[uv:uv+len(ids)] = [
                            (.5+direction*(p[axis]-along)*.022, .864+(p.z-13.34)*.0199)
                            for p in pts]
                    uv += len(ids)
            for i in range(count-1):
                along = (i+1-count/2)*40
                center = (along, s*67.3, 13.34) if axis == 0 else (s*44.8, along, 13.34)
                normal = (0, s, 0) if axis == 0 else (s, 0, 0)
                _eyelet(m, center, normal, (0, 0, 1),
                        ((-2, 3.2), (1.3, 3.2), (1.8, 2.7), (1.8, 2),
                         (1.4, 1.6), (2.05, 1.15), (2.24, .35)), sides=14)


def _brocade_ball(m):
    """Carved ball. Oblique cords disappear into the two gathered caps."""
    center = Vector((18, -44, 41))
    _oval(m, center, (15.3, 15.3, 15.2), 28, 16)
    for s in SIDES:
        for i in range(6):
            path = []
            for j in range(19):
                a = -1.33 + 2.66*j/18
                phi = i*tau/6 + s*(.32+.75*a)
                r = 15.13+.13*s*cos(a*8)
                p = center + r*Vector((cos(phi)*cos(a), sin(phi)*cos(a), sin(a)))
                path.append((*p, .87))
            _ribbon(m, path, sides=7, steps=1)
    for i in range(6):
        a = i*tau/6
        n = Vector((cos(a), sin(a), 0))
        _eyelet(m, center+n*14.4, n, (0, 0, 1),
                ((-.5, 3.7), (1, 3.3), (1.5, 2.6), (1.5, 2), (.72, 1.4)), sides=10)


def _paw(m, s, x, y, z, size, supported=False):
    # Broad, flattened heel, then individual knuckles and recurved claws.
    def point(a, b, h):
        return (x+s*a*size, y+b*size, z+h*size)

    _turned(m, [(z+h*size, x, y+dy*size, rx*size, ry*size)
                for h, dy, rx, ry in ((-.45, 0, 9, 11), (2.4, -.6, 12, 13),
                    (7, -.2, 13, 14), (11.8, 1, 11, 12), (16, 4, 8, 9), (18, 6, 3, 4))])
    for j in range(4):
        a = 5.85*(j-1.5)
        dy = -12 + .36*abs(a)
        dz = 1 if j in (1, 2) else -.2
        if supported:
            dz -= 4 + abs(a)*.34
        _oval(m, point(a, dy, 6+dz), (3.85*size, 7.2*size, 6.3*size), 12, 7)
        _ribbon(m, [(*point(a+da, dy+b, h+dz), r*size)
                    for da, b, h, r in ((.4, -2, 7, 2), (.2, -6, 6.8, 2.5),
                                        (-.2, -8, 5, 1.7), (-.6, -9, 2.5, .45))], sides=8)


def _body(m):
    # Oval seat, tapered back and raised withers. The outside shoulder is
    # higher, the near arm flexed forward over the ball on the arch side.
    _turned(m, [(25.5, 0, 19, 24, 30), (30, 0, 22, 30, 34),
                (39, 0, 23, 33, 36), (53, 0, 22, 35, 37),
                (64, 0, 17, 35, 39), (77, 0, 7, 34, 40),
                (89, 1, -5, 33, 35), (103, 1, -10, 30, 29),
                (113, 1, -15, 26, 24), (119, 1, -18, 19, 14)], 32)
    for s in SIDES:
        _turned(m, [(25.6, s*24, 24, 14, 21), (29, s*25, 23, 17, 24),
                    (40, s*27, 24, 18, 25), (56, s*28, 24, 18.5, 23),
                    (65, s*28, 22, 17.5, 19), (72, s*26, 20, 14, 15),
                    (77, s*24, 18, 10, 9), (78, s*23, 16, 4, 4)], 22)
        _paw(m, s, s*31, 5, 26, .81)
        _ribbon(m, [(s*x, y, z, r) for x, y, z, r in (
            (28, 34, 33, 8.5), (36, 26, 37, 8.8), (35, 13, 40, 7.5), (33, 6, 36, 6))])
        _ribbon(m, [(s*x, y, z, r) for x, y, z, r in (
            (22, -8, 94, 11), (27, -9, 83, 14), (30, -12, 74, 13.5),
            (28, -21, 57 if s == -1 else 67, 12.2),
            (24 if s == -1 else 22, -33, 36 if s == -1 else 64, 10.5))], sides=18)
        # A small concentric hook carried down from each shoulder.
        _ribbon(m, [(s*x, y, z, r) for x, y, z, r in (
            (26, -6, 93, 2.3), (39, -9, 85, 3.3), (43, -10, 79, 3.1),
            (42.5, -16, 73, 2.8), (41, -20, 75, 2.3), (41, -18, 79, 1.65),
            (40, -15.5, 78, .95))])
        # Contoured leaf channel over the haunch, joining the tail brush.
        _ribbon(m, [(s*x, y, z, r) for x, y, z, r in (
            (26, 12, 68, 3.5), (36, 9, 62, 4.75), (42, 10, 55, 4.25),
            (45, 16, 50, 4), (46, 24, 50, 3.8), (46, 28, 56, 3.1),
            (46, 25, 60, 2.5), (45, 20.5, 59, 2), (44, 20.5, 56, .95))])
        for j in range(2):
            _ribbon(m, [(s*x, y, z, r) for x, y, z, r in (
                (38-j, 10+j*3, 62, 1.5), (44-j, 16+j*2, 63+j*3, 2.3),
                (44-j, 25, 64+j*3, 2.2), (43-j, 31, 62+j*3, 1.9),
                (39, 35, 60+j*3, .8))])
    _paw(m, -1, -24, -38, 26, 1.09)
    _brocade_ball(m)
    _paw(m, 1, 18, -38, 54, 1.1, True)
    # The brush sweeps up the arch-facing haunch and returns into the back.
    _ribbon(m, [(-14, 45, 33, 8), (-4, 55, 38, 8.6), (17, 56, 43, 7.7),
                (33, 47, 53, 7), (41, 37, 67, 6.7), (39, 38, 81, 7.2),
                (30, 43, 86, 7.8), (25, 49, 78, 7), (29, 50, 71, 5),
                (33, 47, 71, 2.1)], sides=14)
    for j in range(3):
        h = 5*j
        _ribbon(m, [(22, 52, 49+h, 3), (32, 47, 57+h, 4), (40+j, 41, 70+h, 4.2),
                    (37, 43, 79+h, 3.8), (29, 42, 82+h, 3.5),
                    (22-j, 37, 81+h, 2.8), (17-j, 30, 75+h, 1.5)], sides=8)


def _face(m):
    # The lower jaw steps out from the chest. Leave a dark, recessed opening
    # between its lip and the moustache and turn the corners up into the cheek.
    _turned(m, [(91, 0, -20, 15, 16), (97, 0, -23, 24, 19),
                (106, 0, -23, 29, 19), (115, 0, -23, 33, 23),
                (127, 0, -22, 35, 27), (136, 0, -22, 34, 27.5),
                (144, 0, -20, 31, 25), (149, 0, -19, 26, 22),
                (155, 0, -16, 16, 13), (157, 0, -15, 6, 5)], 32)
    _turned(m, [(90, 0, -38, 9, 8), (94, 0, -41, 17, 12),
                (98, 0, -42, 21, 15), (103, 0, -41, 23, 15),
                (108, 0, -36, 23, 11)], 24)
    _oval(m, (0, -43.5, 109), (23, 7.7, 11.7), 22, mat=DARK)
    _oval(m, (0, -50, 103), (10, 6.7, 3.7), 18, mat=SLATE)
    _ribbon(m, [(0, -50, 106.4, 1.35), (0, -54, 105.7, 1.1), (0, -56, 103, .3)])
    for s in SIDES:
        def stroke(points, **kw):
            _ribbon(m, [(s*x, y, z, r) for x, y, z, r in points], **kw)

        stroke([(0, -56, 100, 2.7), (11, -55, 101, 3.4),
                (19, -50, 105, 3.4), (25, -43, 112, 3), (26, -40, 119, 1.4)])
        # Canines turn inward, the lower pair rise behind them.
        stroke([(13, -55, 116, 3.3), (14, -57.5, 112, 2.9),
                (13, -58, 108, 1.65), (11.5, -57.5, 105, .4)], sides=12)
        stroke([(19, -52, 103, 2.3), (19, -53, 106.5, 1.65), (18.4, -52.3, 109, .3)])
        for j in range(3):
            _oval(m, (s*(1.7+j*3.55), -58+.23*j, 112.5+.14*j),
                  (1.93, 2.3, 2.8), 10, 6)
        _oval(m, (s*21, -38, 120), (12.7, 9.7, 13.2), 18)
        _oval(m, (s*10.3, -52.6, 118), (12, 10.6, 7.6), 20)
        stroke([(.4, -60, 116.7, 2.4), (6, -62, 115, 3),
                (14, -59, 114.5, 3.3), (20, -54, 117, 3),
                (25.5, -48, 122.5, 2.5), (29, -41, 124, 1.8), (29, -38, 122, .6)])
        for j in range(3):
            stroke([(16+j*1.8, -54+j*2.1, 114.5+2*j, 1.7),
                    (24, -48, 114+2.1*j, 2.1), (29, -43, 117+2.5*j, 2.3),
                    (33, -38, 121+2.5*j, 2), (36, -34, 121+3.4*j, .65)])
        for i, j in ((7, 0), (11, 1), (15, 0), (9, -2), (13, -2)):
            _oval(m, (s*i, -62.9+.08*abs(11-i), 119+j), (.72, .66, .68), 10, 5)
        for j in range(3):
            stroke([(15+4*j, -48+4*j, 105, 2.1), (19+4*j, -46+4*j, 103-j, 2.7),
                    (23+4*j, -43+4*j, 103-j, 2.4), (27+3*j, -39+3*j, 107, 1.1),
                    (27+3*j, -35+3*j, 111, .6)])
        # Carve a continuous orbital ridge, with the bead set beneath the lid.
        _oval(m, (s*15, -46.3, 130.7), (10.8, 5.9, 8.6), 20, 10, SLATE)
        _oval(m, (s*14.6, -48.3, 130.9), (7.85, 6, 7.1), 20, 10)
        _eyelet(m, (s*14.6, -52.4, 131), (s*.17, -1, -.02), (1, 0, 0),
                ((-2, 5.3), (1.2, 5.1), (2.1, 4.35), (2.3, 3.6), (1.1, 3.1)), SLATE, 20)
        _oval(m, (s*14.2, -54.6, 130.8), (3, 1.6, 3.3), 16, 8, BRASS)
        stroke([(5.7, -50, 128, 1.9), (10, -51.7, 125, 2.3), (17, -51, 124, 2.35),
                (23, -48.5, 127.5, 2.2), (26.5, -44, 132, 1.25), (28, -40, 133.7, .6)])
        stroke([(5.6, -50.3, 129, 2.3), (10, -53, 133, 2.3),
                (17, -52, 136, 2.6), (23.5, -47, 136, 2.6), (27.4, -42, 133, 1.3)])
        stroke([(3, -47, 132, 3.1), (9, -50, 137, 4.7), (16, -48, 141, 5.25),
                (23, -43, 144.6, 4.5), (29, -38, 143.1, 4.1), (31, -37, 138.6, 3.55),
                (27.5, -39.7, 135.4, 2.67), (25.5, -42.1, 137.2, 1.6)], sides=12)
        stroke([(4, -47, 138, 2.1), (8, -48, 143, 2.7), (17, -45, 147.5, 3),
                (24, -39, 150, 2.4), (27, -34, 149, .55)])
        stroke([(1.9, -48, 128, 3.9), (4, -51, 132, 3.6), (3.5, -49, 137.6, 2.5),
                (1.75, -46, 141, 1.2), (1, -44, 144, .55)])
    # Flared nostrils. Return each rim into a deep, smaller recess.
    _turned(m, [(118, 0, -56, 3, 4), (120, 0, -58, 6, 6),
                (123, 0, -59, 9, 8), (126.5, 0, -58.5, 10, 9.3),
                (129, 0, -56, 9, 8), (130, 0, -53, 7, 7),
                (134, 0, -50, 4, 5), (136, 0, -49, 2.5, 3)], 24)
    for s in SIDES:
        _eyelet(m, (s*8.5, -62.55, 125.9), (s*.64, -1, -.08), (1, 0, 0),
                ((-6.7, 4.2), (-1.2, 5), (1.2, 4.6), (2.5, 4), (2.9, 3.4),
                 (2.5, 2.75), (1, 2.35), (-3.4, 1.8)), sides=20)
    _ribbon(m, [(0, -64, 124.5, 1.3), (0, -64.3, 121, 1.6), (0, -62, 119, 1), (0, -57, 118, .7)])
    for k in range(-2, 3):
        r = abs(k)
        _ribbon(m, [(4*k, -51, 97+r, 3.5), (5*k, -52, 92, 3.65),
                    (5*k, -50, 88+r, 3), (4*k, -46, 85+r, 2),
                    (4*k, -43, 83+r, .63)])


def _lock(m, center, normal, radius, turn, phase):
    """A rounded lock with a spiral following its falling outer surface."""
    n = Vector(normal).normalized()
    u = n.cross(Vector((0, 0, 1)) if abs(n.z) < .8 else Vector((0, 1, 0))).normalized()
    v = n.cross(u)
    _eyelet(m, center, n, u,
            [(radius*d, radius*r) for d, r in (
                (-1.4, .47), (-.45, .96), (-.05, 1.04), (.39, 1),
                (.65, .88), (.84, .65), (.95, .36), (.97, .09))], sides=14)
    path = []
    for j in range(27):
        f = j/26
        a = turn*8.2*f + phase
        r = .09 + .88*f
        depth = 1.02 - .11*f - .43*f**3
        p = Vector(center) + radius*(r*(u*cos(a)+v*sin(a)) + depth*n)
        path.append((*p, radius*(.11+.092*sin(pi*f)+.026*f)))
    _ribbon(m, path, sides=7, steps=1)


def _mane(m):
    # Two banks of staggered rosettes, turning from the temples over the poll.
    for s in SIDES:
        for j, (x, y, z, r) in enumerate(((23, -19, 97, 8.5), (30, -19, 108, 9),
                (35, -19, 122, 8.8), (34, -20, 136, 8.7), (18, -18, 151, 9))):
            _lock(m, (s*x, y, z), (s*.63, -.88, (z-121)/55), r, s, j*1.6)
        for j, (x, y, z) in enumerate(((24, 6, 91), (29, 3, 105), (33, 0, 119),
                                       (32, 0, 134), (24, 1, 146), (10, -1, 153))):
            _lock(m, (s*x, y, z), (s*x/28, .74, (z-120)/36), 9.45, -s, j*1.4)
        # Fluted, forward cupped ear. The outer rim folds back into the crown.
        _oval(m, (s*29.5, -19, 148), (9.8, 8.5, 10.7), 16)
        _oval(m, (s*30, -24, 149), (7, 4.95, 7.6), 14, 8, SLATE)
        _ribbon(m, [(s*x, y, z, r) for x, y, z, r in (
            (19, -23, 146, 3.8), (24, -25, 153, 4.1), (32, -24, 158, 3.9),
            (38, -22, 157, 3.25), (40, -23, 152, 3), (37, -26, 146, 3.2),
            (31, -28, 143, 3.3), (29, -29, 147, 2.3), (32, -29, 150, 1.3))], sides=10)
    _lock(m, (0, -18, 152.67), (0, -.72, .87), 9.75, 1, -.9)
    # Crown curls narrow into a V down the neck, visible from both returns.
    for z, y, count in ((142, 11, 3), (128, 14, 4), (114, 16, 3),
                        (100, 21, 2), (88, 28, 1)):
        for i in range(count):
            x = (i - (count-1)/2)*14.5
            _lock(m, (x, y-.013*x*x, z), (x/29, 1, .36), 9.1, 1 if x >= 0 else -1, z)


def _pendant(m):
    """A patinated bell on a timber toggle, below the chin."""
    for s in SIDES:
        _ribbon(m, [(s*x, y, z, 2.95) for x, y, z in (
            (30, -23, 88), (26, -34, 83), (19, -39, 80),
            (10, -43, 78), (0, -45, 77))], SLATE)
    _ribbon(m, [(-9, -45, 77, 2.1), (0, -47, 76, 2.45),
                (9, -45, 77, 2.1)], 'TimberWrap')
    _ribbon(m, [(-3, -46, 71, 1.45), (-3, -46, 76, 1.45),
                (0, -47, 79, 1.5), (3, -46, 76, 1.45), (3, -46, 71, 1.45)], BRASS)
    _turned(m, [(z, 0, -47.25, r, r) for z, r in (
        (57, 2), (58, 5), (61, 7.3), (63, 8.4), (64, 8.4),
        (65, 7.5), (69, 6.6), (71.5, 4.4), (72, 2.7))], 22, BRONZE)
    for h, r in ((61, 7.55), (65, 7.85), (69, 6.8)):
        _turned(m, [(z, 0, -47.25, a, a) for z, a in (
            (h-.67, r-.6), (h-.4, r+.2), (h+.25, r+.2), (h+.56, r-.6))], 26, BRASS)
    for s in SIDES:
        _ribbon(m, [(s*x, -47.25+y, z, r) for x, y, z, r in (
            (3.5, -1, 58, .5), (3.6, -3, 58.6, .67), (3.1, -5.6, 60.1, .72),
            (2.8, -7, 62.1, .95), (3, -7.5, 63, .86))], BRASS, sides=7)


def carve(m):
    _pedestal(m)
    start = len(m.faces)
    _body(m)
    _pendant(m)
    with m.frame((-1, 0, 0), 13):
        _mane(m)
        _face(m)
    _stone_uv(m, start)
    m.eye = ((185, -242, 148), (0, 0, 91))
    m.inside = ((273, 110, 158), (0, 0, 103))
