"""Customs lane basketry and tea packing. Dimensions in centimetres.

All pieces face -Y in the studio. The split cane uses the unwound portions
of the bamboo mat on the Household sheet. A second set of bindings uses
the dry indigo cloth already on the shop's tea service.
"""
from math import cos, dist, pi, sin, tau

from build_shuangjin_details import BLUE, BRASS, CLAY, IRON, LINEN, WOOD, DISK

SIDES = (-1, 1)
CANE = 9
SPLINT = 5
CORD = 21
RED = 19


def _cane(m, rings, band=0, closed=False):
    """Unroll each loft along the fibre, clear of the mat's sewn seams."""
    start = len(m.faces)
    m.loft(rings, CANE, closed)
    # Each of the six strips occupies one continuous portion of a real slat.
    x = (49, 110, 148, 224, 263, 339)[band % 6]
    count = len(rings[0])
    sides = len(rings) if closed else len(rings)-1
    lengths = [0.]
    for j in range(sides):
        lengths.append(lengths[-1] + dist(rings[j][0], rings[(j+1) % len(rings)][0]))
    u0 = (512+x)/2048
    for j in range(sides):
        y0, y1 = (1-(1152 + 247*lengths[k]/lengths[-1])/2048 for k in (j, j+1))
        for i in range(count):
            # Give both broad faces the full width of the strip.
            u1 = u0 + (16 if i % 2 == 0 else 6)/2048
            k = start + 2*(j*count+i)
            m.face_uvs[k] = ((u0, y0), (u1, y0), (u1, y1))
            m.face_uvs[k+1] = ((u0, y0), (u1, y1), (u0, y1))


def _strap(m, path, axis, width, depth, tone=0, fabric=None, closed=False):
    """Bend a flat band with a fixed width axis perpendicular to the path."""
    from mathutils import Vector

    points = list(map(Vector, path))
    up = Vector(axis).normalized()
    rings = []
    for i, point in enumerate(points):
        p = points[i-1 if i or closed else 0]
        q = points[(i+1) % len(points) if closed else min(i+1, len(points)-1)]
        normal = (q-p).cross(up).normalized()
        across = normal.cross((q-p).normalized())
        rings.append([tuple(point + s*width*.5*across + t*depth*.5*normal)
                      for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    if fabric is None:
        _cane(m, rings, tone, closed)
    else:
        m.loft(rings, fabric, closed)


def _ring(m, pos, radius, width, gauge, tile=None, sides=44, band=0):
    x, y, z = pos
    path = [(x+radius*cos(tau*i/sides), y+radius*sin(tau*i/sides), z) for i in range(sides)]
    _strap(m, path, (0, 0, 1), width, gauge, band, tile, True)


def _stake(center, angle, width, thick):
    """Counterclockwise section of one radially cut stake, looking down."""
    x, y, z = center
    return [(x + a*cos(angle) - b*sin(angle), y + a*sin(angle) + b*cos(angle), z)
            for a, b in ((-thick, -width), (thick, -width), (thick, width), (-thick, width))]


def _basket(m, *, unfinished):
    """Plait over alternate uprights. Leave the last course of the workpiece loose."""
    count = 24
    courses = 10 if unfinished else 12
    pitch = 2.15 if unfinished else 2
    bottom = 2.3
    top = bottom + pitch*courses

    def radius(z):
        f = min(1, max(0, (z-bottom)/(top-bottom)))
        return 17.5 + 6.6*f + 1.6*sin(f*pi)

    def at(angle, z, dr=0):
        r = radius(z) + dr
        return r*cos(angle), r*sin(angle), z

    m.spin((0, 0, 0), (35.8, 35.8, bottom), DISK, WOOD, 48)
    m.spin((0, 0, bottom-.1), (34, 34, .7), DISK, 8, 48)
    for k in range(count):
        angle = tau*k/count
        rings = [_stake(at(angle, z), angle, radius(z)*.0705, .31)
                 for z in (1, bottom, 6, 10, 14, 18, 22, top+.35)]
        if unfinished:
            # Shaved ends fan out above the wet wall, with different cut
            # lengths and springback. The two nearest stakes hold a fid.
            length = 22 + 8*sin(3*angle) + 3.5*cos(7*angle) + (k % 3)*1.5
            for f in (.23, .54, .82, 1):
                theta = angle + .044*f*f*sin(4*angle)
                flare = (4.8 + 2.6*sin(5*angle))*f*f
                p = at(theta, top + f*length, flare)
                rings.append(_stake(p, theta, 1.68-.56*f, .31-.14*f))
        _cane(m, rings, k+1)

    for j in range(courses):
        center = bottom + pitch*(j+.5)
        open_end = unfinished and j == courses-1
        rings = []
        for k in range(count-5 if open_end else count):
            dr = .56 if (j+k) % 2 else -.57
            for fraction in (-.33, 0, .33):
                angle = (k+fraction)*tau/count
                # Match the taper of the uprights on both edges of the band.
                rings.append([at(angle, center+dz*pitch, dr+t)
                              for dz,t in ((-.46, -.25), (.46, -.25), (.46, .25), (-.46, .25))])
        if open_end:
            for step in range(1, 13):
                f = step/12
                angle = (count-5.67+step*.41)*tau/count
                z = center + 2.8*sin(f*pi) - 11.2*f*f
                rings.append([at(angle, z+dz*pitch, 1.05+5.9*f+t)
                              for dz,t in ((-.46, -.21), (.46, -.21), (.46, .21), (-.46, .21))])
        if j in (2, 3) or (not unfinished and j == 9):
            m.loft(rings, BLUE if j != 3 else CLAY, not open_end)
        else:
            _cane(m, rings, 3*j+j//2, not open_end)

    _ring(m, (0, 0, 2.15), 17.94, 2.2, 1.12, band=4)
    _ring(m, (0, 0, 1.08), 17.9, .64, 1.22, CLAY)
    if unfinished:
        # A bone fid, parked through the mouth of a gap so the next
        # strip can be pulled through. Bind the end with a red ferrule.
        m.cord([(8, -22.5, 16), (9.8, -23.4, 23), (12, -25.1, 30)], .66, LINEN, 10)
        m.cord([(11.7, -24.9, 29), (14, -26.5, 35)], 1.25, WOOD, 12)
        m.cord([(11.7, -24.9, 29), (12.17, -25.25, 30.25)], 1.33, RED, 12)
        m.hulls.append(((0, 0, 0), (46, 46, top)))
    else:
        _rim_and_handle(m, top)


def _rim_and_handle(m, z):
    for r in (23.33, 24.64):
        _ring(m, (0, 0, z+.2), r, 2.85, 1.42, band=1)
    _ring(m, (0, 0, z+1.46), 24, .6, 2.52, CLAY)
    for i in range(18):
        a = tau*i/18
        path = [((24+r)*cos(a), (24+r)*sin(a), z+t)
                for r, t in ((-1.6, -.9), (-1.65, 1.3), (-1.25, 2.04),
                             (1.3, 2.04), (1.65, 1.3), (1.6, -1.31), (-1.6, -.9))]
        m.cord(path, .49, LINEN if i % 3 else BLUE, 6)

    # Two laminations of bent cane with bound ends and a wound centre grip.
    for dr in (-.36, .36):
        arc = [((23.05+dr)*cos(pi*i/40), 0, z+3.8 + (22.5+dr)*sin(pi*i/40))
               for i in range(41)]
        _strap(m, [(23+dr, 0, z-8)] + arc + [(-23-dr, 0, z-8)],
               (0, 1, 0), 3.4, .84, 1 if dr > 0 else 3)
    for s in SIDES:
        for h in (z-3, z-1.4, z+.2, z+1.8):
            path = [(s*23.75 + 2.14*cos(tau*k/8), 2.8*sin(tau*k/8), h) for k in range(9)]
            m.cord(path, .71, BLUE, 6)
    for i in range(-7, 8):
        angle = pi/2+i*.041
        path = [((23.05+1.52*cos(tau*k/10))*cos(angle),
                 2.15*sin(tau*k/10), z+3.8+(22.5+1.52*cos(tau*k/10))*sin(angle))
                for k in range(11)]
        m.cord(path, .515, CORD if abs(i) < 6 else CLAY, 6)
    # The delivery is wrapped before going out to the pier. The paper
    # bundle in the base supports the two smaller sample bricks.
    _parcel(m, (0, 0, 2.8), (26, 20, 13.5), BLUE)
    for i in SIDES:
        _parcel(m, (i*7.46, 0, 16.3), (14.38, 23, 9.3), LINEN if i > 0 else SPLINT)
    m.hulls.extend([((0, 0, 0), (46, 46, z+2)), ((0, 0, z+2), (41, 4, 24))])


def _parcel(m, pos, size, paper):
    x, y, z = pos
    w, d, h = size
    m.block(pos, size, paper, .88)
    # Soft end fold, crossed cord and shop seal. The doubled return is
    # short enough for the ends to lie flat under the closing slat.
    m.block((x, y-.6, z+h-.18), (w-.7, d*.49, .30), paper, .06)
    for dx, dy in ((0, d*.5), (w*.5, 0)):
        m.cord([(x-dx, y-dy, z+.35), (x-dx, y-dy, z+h-.44),
                (x-dx*.93, y-dy*.93, z+h+.13), (x+dx*.93, y+dy*.93, z+h+.13),
                (x+dx, y+dy, z+h-.46), (x+dx, y+dy, z+.35)], .24, WOOD, 6)
    m.block((x+w*.21, y+d*.21, z+h-.08), (3.2, 3.15, .41), RED, .08)
    m.block((x+w*.21, y+d*.21, z+h+.11), (2.13, 2.08, .33), CLAY, .065)


def _anise(m, x, y, z, angle, scale):
    """Eight canoe-shaped pods and exposed seeds, open on the upper face."""
    def point(u, v, h):
        return x+scale*(u*c-v*s), y+scale*(u*s+v*c), z+scale*h

    for k in range(8):
        a = angle + k*tau/8
        c, s = cos(a), sin(a)
        section = [(-.03, .42), (-.96, .7), (-1., .03), (0, -.8), (1., .03), (.96, .7)]
        rings = []
        for u, size, h in ((.13, .21, .33), (1.44, .58, .57), (2.58+.17*sin(3*a), .18, .73)):
            rings.append([point(u, v*size, h+t*size) for v,t in section])
        m.loft(rings, CLAY if k % 3 else 10)
        m.spin(point(1.45, 0, .78), (.55*scale, .55*scale, .48*scale),
               [(.7, 0), (1, .45), (.61, 1)], 11, 6)


def _spices(m):
    # Lacquered tasting tray. Short rail tenons sit in the upright cheeks.
    w, d, _ = m.size
    m.block((0, 0, 0), (w, d, 2.4), WOOD, .4)
    for s in SIDES:
        m.block((0, s*(d/2-1.45), 2.1), (w-2.7, 2.8, 3.5), WOOD, .44)
        m.block((0, s*(d/2-1.45), 4.2), (w-2.6, 2.92, .45), BRASS, .08)
        m.block((s*(w/2-1.24), 0, 2), (2.45, d-.58, 5.7), WOOD, .48)
        for t in SIDES:
            m.spin((s*(w/2-1.24), t*18, 7.55), (.89, .89, .32), DISK, BRASS, 8)
        m.cord([(s*31.7, -8, 7), (s*31.7, -6.8, 11), (s*31.7, -5, 12.5),
                (s*31.7, 5, 12.5), (s*31.7, 6.8, 11), (s*31.7, 8, 7)], .78, IRON, 10)
        m.cord([(s*31.7, -4, 12.5), (s*31.7, 4, 12.5)], 1.13, WOOD, 10)

    # A celadon footed dish with a turned brass lip. The star anise seats
    # on a bed of the same dark shells, visible between the individual pods.
    dish = [(.64, 0), (.67, .12), (.86, .29), (1, .93), (.99, 1),
            (.95, .98), (.77, .35), (.62, .26)]
    m.spin((-14, -.6, 2.4), (31, 31, 11), dish, 1, 40)
    m.hoop((-14, -.6, 12.54), (15.43, 15.43), .26, BRASS)
    m.spin((-14, -.6, 5.24), (27.3, 27.3, 7.4),
           [(.77, 0), (1, .49), (.96, .73), (.13, 1)], 10, 32)
    for k in range(19):
        a = k*2.398+.127*sin(k)
        r = 2.69*(k+.1)**.5
        _anise(m, -14+r*cos(a), -.6+r*sin(a), 12.48-.17*r, a*1.41, .94+.146*cos(7*a))
    _anise(m, -4.5, -17.4, 2.27, -.25, .89)

    # A stack of rolled bark on an indigo mat. Roll the cut edge through
    # more than one revolution so the cross section is still open.
    m.block((15.28, 0, 2.4), (26, 36, 1.72), BLUE, .33)
    for j, n in enumerate((5, 4, 3)):
        for i in range(n):
            x, z = 15.5 + (i-(n-1)/2)*4.2, 6.10+j*3.45 - (.23 if (j, i) == (2, 1) else 0)
            length = 14.2 + 2.2*sin(3.5*i+.8*j)
            path = []
            for k in range(22):
                a = k*.436 + i*1.2 + .59*j
                radius = 2.32 - .064*k
                path.append((x+radius*cos(a), -.54*j, z+radius*sin(a)))
            _strap(m, path, (0, 1, 0), length*2, .38, fabric=CLAY if (i+j) % 2 else RED)
    for y in (-8, 8):
        path = [(4.64, y, 5.78), (5.6, y, 4.29), (25.2, y, 4.29), (26.38, y, 6.3),
                (21.66, y, 15.38), (9.39, y, 15.38), (4.64, y, 5.78)]
        m.cord(path, .48, CORD, 6)
        m.cord([(16, y, 15.62), (17, y-1.2, 16.42), (20.8, y-2.6, 15.55)], .4, LINEN, 6)
    m.hulls.append(((0, 0, 0), (w, d, 13)))


def _tea_case(m):
    """Lift the merchant's lid to the second stop, exposing a row of tea bricks."""
    w, d, h = m.size
    m.block((0, 0, 0), (w-2, d-3, 3.5), WOOD)
    # Open box and close fitting sliding cover. The front and back have
    # two timber runners each so the lever cannot slip into the parcels.
    for s in SIDES:
        for i in range(5):
            m.block((0, s*22.6, 3.3+7.38*i), (w-6, 2.9, 7.4), SPLINT if i == 3 else WOOD, .25)
        for i in range(4):
            m.block((s*32.24, 0, 3.36+9.54*i), (2.9, 44, 9.56), WOOD, .34)
        m.block((0, s*22.5, 40.1), (w-4, 5.6, 2.6), WOOD)
        m.block((0, s*23.64, 42.46), (w-2, 3.18, 4.4), WOOD, .48)
        m.block((0, s*22.49, 46.36), (w, 6, 2.64), WOOD, .47)
        for x in (-29.55, 29.55):
            m.block((x, s*24.21, 1.21), (5.53, 1.49, 39.8), IRON, .24)
            m.block((x, s*21.4, .93), (5.5, 6.87, 2.14), IRON, .24)
            for zz in (4.86, 20.4, 37.16):
                m.cord([(x, s*24.31, zz), (x, s*25.52, zz)], .68, BRASS)
        # Carry the weight in two rope beckets through reinforced cheeks.
        for y in (-9, 9):
            m.block((s*33.92, y, 25.3), (1.23, 6.2, 6.6), IRON, .47)
            m.cord([(s*33.2, y, 26.45), (s*36.04, y, 26.45)], 1.65, WOOD)
        m.cord([(s*35, -9, 26.5), (s*37, -8.2, 22.6), (s*37.5, -5.4, 19.3),
                (s*37.5, 5.4, 19.3), (s*37, 8.2, 22.6), (s*35, 9, 26.5)], 1.11, CORD, 10)
        m.cord([(s*37.5, -4.81, 19.3), (s*37.5, 4.81, 19.3)], 1.3, CLAY, 10)

    # Four covered bricks in the bottom tier and two at the open end.
    for x in (-15, 15):
        for y in (-10.3, 10.3):
            m.block((x, y, 3.48), (29, 19.88, 15.6), LINEN, 1)
    for i, y in enumerate((-10.3, 10.3)):
        _parcel(m, (-15.27, y, 19.08), (28.95, 19.55, 19.54), (SPLINT, LINEN)[i])
    for i in range(4):
        m.block((2.07+i*8.78, 0, 42.68), (8.8, 43.9, 3.5), WOOD, .33)
    for y in (-16, 16):
        m.block((15.48, y, 46.16), (32.28, 3.29, 2.84), WOOD, .37)
        for x in (2, 28):
            m.spin((x, y, 48.7), (1.29, 1.29, .47), DISK, BRASS, 8)
    # Paper seal and square chop on a piece of indigo braid. Keep the
    # overlap between the two halves visible, clear of the pegged battens.
    m.block((14.72, 0, 46.14), (19.54, 24, .49), BLUE, .09)
    m.block((14.72, 0, 46.56), (10.2, 25.3, .36), 6, .07)
    m.block((14.72, -6, 46.88), (5.8, 5.8, .31), RED, .06)
    for dx, dy in ((-1.23, -1.34), (-1.23, 1.32), (1.37, .1)):
        m.block((14.72+dx, -6+dy, 47.1), (1.3, 1.53, .26), 4, .052)
    m.hulls.append(((0, 0, 0), (w-2, d-1, h)))


def _tools(m):
    """Strip gauge, fid, shaving curls and bound set of pared splints."""
    w, d, _ = m.size
    m.block((0, 0, 0), (w, d, 1.95), WOOD, .52)
    m.block((0, 0, 1.88), (w-1.5, d-1.5, .82), 15, .17)
    # A short wedged width gauge and a partly drawn strip. The stock
    # continues through the slot, then lifts above the exit side.
    for s in SIDES:
        m.block((-13, -6+s*3.93, 2.7), (14, 4.4, 4.15), WOOD, .72)
        for x in (-17.42, -8.5):
            m.spin((x, -6+s*3.93, 6.71), (1.15, 1.15, .38), DISK, BRASS, 10)
    m.block((-12.68, -6, 5.24), (3.45, 8.83, 2.33), IRON, .36)
    m.block((-9.81, -6, 3.06), (3.29, 3.56, 5.4), WOOD, .42)
    m.block((-9.81, -6, 7.87), (3.46, 3.86, .84), BRASS, .11)
    _strap(m, [(-30, -6, 2.85), (-14, -6, 2.85), (-6, -6, 2.86),
               (-1, -6, 3.71), (5.2, -6, 3.88), (13, -6, 2.9)],
           (0, 1, 0), 2.83, .33, 2)
    # The bronze point is sunk into a shouldered hardwood grip.
    m.cord([(-5, -13, 4), (9.2, -12.6, 4)], 1.34, BRASS, 10)
    m.cord([(8.5, -12.6, 4), (9.4, -12.6, 4.2), (21, -12.2, 4.35)], 1.59, WOOD, 12)
    for x in (9, 10.35, 20.3):
        m.cord([(x-.35, -12.57, 4.29), (x+.35, -12.54, 4.29)], 1.77, IRON, 10)
    # Two layers of springy stock pressed between cloth bindings.
    for k in range(12):
        j, i = divmod(k, 6)
        y = 2.46+i*2.26
        z = 2.97 + .63*j
        _strap(m, [(-29+2.8*sin(k*2), y, z), (-17, y, z), (11, y, z),
                   (18, y, z+.42), (24+5*cos(k), y+.42*j, z+j*(1.2+.34*i))],
               (0, 1, 0), 2.08, .58, k)
    for x in (-16, 10):
        _strap(m, [(x, 1.25, 2.72), (x, 1.34, 3.84), (x, 2.4, 4.04),
                   (x, 13.77, 4.04), (x, 14.99, 3.91), (x, 15, 2.72)],
               (1, 0, 0), 3.3, .29, fabric=BLUE)
        m.cord([(x, 1.12, 2.83), (x, 1.31, 4.18), (x, 14.68, 4.18), (x, 15.2, 2.78)], .21, CORD)
    for i in range(3):
        path = []
        for j in range(27):
            a = j*.433
            r = 2.85 - j*.062
            path.append((18+5.8*i+r*sin(a), -4-i*1.67, 5.61-r*cos(a)))
        _strap(m, path, (0, 1, 0), 1.28, .23, 2+i)
    m.hulls.append(((0, 0, 0), (w, d, 7.2)))


def _pin(m, x, y, z, tile=BRASS, radius=.68):
    """Flush rivet on a rail facing the customer."""
    m.cord([(x, y+.31, z), (x, y-.42, z)], radius, tile, 10)


def _pull(m, x, y, z):
    m.block((x, y, z-2.84), (6.1, .84, 5.68), BRASS, .17)
    for dx in (-2.12, 2.12):
        _pin(m, x+dx, y-.28, z, IRON, .48)
    m.cord([(x, y, z+.04), (x, y-2.24, z+.04)], .81, BRASS, 10)
    m.hoop((x, y-1.73, z-3.05), (3.18, 3.27), .5, IRON, True)


def _leg(m, x, y, height, gauge=8):
    # Slight waist above a dark shod foot. Keep all four feet on the floor.
    rings = []
    for z, f in ((0, .87), (1.16, 1), (3.31, 1), (5.62, .84),
                 (7.92, .84), (10.1, 1), (height, 1)):
        a = .5*gauge*f
        b = a-.59
        rings.append([(x+i, y+j, z)
                      for i,j in ((-b, -a), (b, -a), (a, -b), (a, b),
                                  (b, a), (-b, a), (-a, b), (-a, -b))])
    m.loft(rings, WOOD)
    m.block((x, y, 1.46), (gauge+.38, gauge+.38, 1.72), IRON, .29)
    m.block((x, y, 10.41), (gauge+.46, gauge+.46, 1.24), BRASS, .24)


def _frame(m, base, gauge=8):
    w, d, h = m.size
    a, b = w*.5-7, d*.5-7
    for s in SIDES:
        for t in SIDES:
            _leg(m, s*a, t*b, h-5, gauge)
        for z, size in ((base, 6.5), (h-16, 10)):
            m.block((0, s*b, z), (2*a-gauge+.4, 5.6, size), WOOD, .68)
            m.block((s*a, 0, z), (6.1, 2*b-gauge+.4, size), WOOD, .51)
        for z in (base+3.3, h-10.5):
            _pin(m, a*s, -b-gauge*.5, z)
    m.block((0, 0, h-5.22), (w, d, 5.22), WOOD, 1.04)
    m.block((0, 0, h-7.82), (w-3.14, d-3.28, 2.85), WOOD, .69)
    return a, b


def _mat_panel(m, x, y, z, width, height):
    """Inset cane ventilation panel, repeated through the side of the goods counter."""
    m.block((x, y, z), (width, 3.4, height), WOOD)
    for i in range(16):
        u = (i/15-.5)*(width-8.6)
        _strap(m, [(x+u, y-1.69, z+1.8), (x+u, y-1.73, z+height-1.8)],
               (1, 0, 0), (width-11.2)/16, .8, i)
    for s in SIDES:
        m.block((x+s*(width*.5-1.54), y-2.14, z), (3, 2.76, height), WOOD, .42)
        m.block((x, y-2.16, z+(.5+s*.5)*(height-3.4)), (width, 2.89, 3.4), WOOD, .46)
        m.block((x+s*(width*.5-4.4), y-2.51, z+1.67), (1.15, 1.7, height-3.37), CLAY, .21)
    for f in (.24, .78):
        m.block((x, y-2.25, z+f*height), (width-4, 1.3, 2.21), WOOD, .31)
        for dx in (-.37, -.21, 0, .21, .37):
            _pin(m, x+dx*width, y-2.72, z+f*height+1.1, radius=.51)


def _counter(m):
    """Heavy counter with paired reed panels, brass keyplate and sliding rear doors."""
    w, d, h = m.size
    a, b = _frame(m, 13)
    m.block((0, 0, 18.5), (w-19.5, d-19.3, 3.1), WOOD)
    m.block((0, -b, 18.7), (7.32, 6.35, h-34), WOOD)
    for s in SIDES:
        _mat_panel(m, s*a*.5, -b+.22, 19, a-7.24, 61.5)
        m.block((s*a*.5, b+s*1.46, 19), (a+1.5, 2.82, 61.45), WOOD)
        m.block((s*8.8, b+s*1.46+1.42, 46.02), (3.24, .84, 13.24), IRON, .17)
        for j in range(6):
            y = 8.67*(j-2.5)
            m.block((s*a, y, 18.66), (4.4, 8.78, 62.4), WOOD, .57)
        for z in (24, 71.06):
            m.block((s*(a+2.46), 0, z), (2.82, d-18, 4.25), WOOD, .37)
        m.block((s*(a+2.02), 0, 30), (2.4, 31, 36), CANE)
        for y in (-16, 16):
            m.block((s*(a+2.45), y, 29.5), (2.8, 2.6, 37), CLAY, .41)
        for z in (28.25, 65.7):
            m.block((s*(a+2.5), 0, z), (2.87, 35, 2.7), WOOD, .35)
    m.block((0, -b-3.21, 59.5), (10.8, 1.42, 12.37), BRASS, .25)
    _pull(m, 0, -b-3.97, 67.22)
    for s in SIDES:
        m.block((0, s*(d*.5-1.6), h-6.88), (w-4.5, .76, 1.04), CLAY, .14)
    m.hulls.append(((0, 0, 0), m.size))


def _return_case(m):
    """Three drawers above a pair of ventilated cubbies. Leave one drawer ajar."""
    w, d, h = m.size
    a, b = _frame(m, 12.35)
    # Recessed skirting keeps the parcel bins well above the damp boards.
    m.block((0, 0, 1.89), (w-21, d-16, 14.22), WOOD)
    m.block((0, 0, 2.46), (w-19, d-15, 2.7), IRON, .43)
    m.block((0, 0, 18.34), (w-18, d-18, 3.33), WOOD)
    m.block((0, 0, 50.24), (w-18, d-17, 3.44), WOOD)
    m.block((0, b, 19), (w-19, 4, 50), WOOD)
    m.block((0, 0, 19), (3.6, d-16, 32), WOOD)
    for s in SIDES:
        m.block((s*a, 0, 18), (4.7, d-20, 53), WOOD)
        for j in range(8):
            m.block((s*(6.83+j*8.49), -b+1.86, 20.72), (4.43, 3.28, 30), WOOD, .69)
        # Flat bundles ready to be bound on the work surface.
        for i in range(3):
            m.block((s*36.6, .83, 21.61+i*8.6), (60, 26, 8.64), (SPLINT, BLUE, LINEN)[(i+s) % 3], 1.1)
            for dx in (-13, 13):
                m.block((s*36.6+dx, -12.11, 21.62+i*8.6), (1.26, .52, 8.57), CLAY, .1)
    for i in range(3):
        x = (i-1)*46.84
        y = -b-(2.58 if i == 1 else 0)
        m.block((x, y+3.3, 53.43), (46.14, 14, 14.53), WOOD, .64)
        m.block((x, y-3.66, 54.6), (43.81, 1.86, 12.3), WOOD, .33)
        _pull(m, x, y-4.61, 62.88)
    m.hulls.append(((0, 0, 0), (w, d, h)))


def _hanging_tray(m, x, z, radius, pierced):
    """Hang a sorting screen or a lined winnowing tray from the same beam."""
    # Build lying face up on the bench. Rotate the whole tray so gravity
    # points down the handle line and the working face looks out at the street.
    start = len(m.verts)
    if pierced:
        step = radius/9.45
        for axis in (0, 1):
            for j in range(-9, 10):
                y = j*step
                reach = (radius**2-y*y)**.5
                path = [(-reach, y, 0)]
                for k in range(-9, 10):
                    if abs(k*step) < reach-.9:
                        path.append((k*step, y, .31 if (k+j+axis) % 2 else -.31))
                path.append((reach, y, 0))
                if axis:
                    path = [(t, u, v) for u, t, v in path]
                _strap(m, path, (1, 0, 0) if axis else (0, 1, 0), 2.67, .66, j+2*axis)
    else:
        m.spin((0, 0, -1.5), (2*radius, 2*radius, 2.5), DISK, 8, 48)
    _ring(m, (0, 0, 1.63), radius, 7.6, 1.48, band=4)
    _ring(m, (0, 0, 4.55), radius, 1.8, 2.1, WOOD)
    _ring(m, (0, 0, -1.39), radius, 1.87, 2, CLAY)
    for i in range(10):
        a = tau*i/10
        path = [((radius+r)*cos(a), (radius+r)*sin(a), h)
                for r, h in ((-1.41, 1.3), (-1.53, 5.73), (1.29, 5.8),
                             (1.54, -2.64), (-1.48, -2.83), (-1.41, 1.3))]
        m.cord(path, .78, BLUE if i % 2 else CORD, 6)

    for i in range(start, len(m.verts)):
        u, v, t = m.verts[i]
        m.verts[i] = (x+u, 3-t, z+v)
    # Two suspension loops converge over the projecting peg.
    m.cord([(x, -4, 215), (x, 21, 215)], 2.26, WOOD, 12)
    m.cord([(x, -5, 215), (x, -2.84, 215)], 2.66, BRASS, 12)
    for s in SIDES:
        m.cord([(x+s*radius*.54, 1, z+radius*.84), (x+s*2.38, 2, 215.2),
                (x, 2, 217.6)], .88, CORD)


def _sieve_rack(m):
    """Two hung trays above a low day chest and the merchant's sample rolls."""
    w, d, h = m.size
    for s in SIDES:
        for t in SIDES:
            _leg(m, s*78, t*25, 72, 9)
        m.block((s*78, 0, 14), (7, 47, 56), WOOD)
        m.block((0, s*25, 13), (157, 7, 7), WOOD)
        m.block((0, s*25, 65), (157, 7, 7), WOOD)
    m.block((0, 0, 19.5), (157, 53, 4.12), WOOD)
    m.block((0, 0, 70.67), (w, d, 5.33), WOOD, 1.12)
    m.block((0, 25, 19), (154, 4, 49), WOOD)
    m.block((0, -24.76, 18.74), (5.4, 6.86, 47.88), WOOD)
    for s in SIDES:
        m.block((s*38, -24.4, 19), (71.5, 4.24, 48), WOOD)
        m.block((s*38, -26.7, 24.6), (62.6, 1.5, 36.84), CANE, .28)
        _pull(m, s*11.28, -27.67, 48.66)
        for z in (26, 55):
            m.block((s*70, -27.42, z), (12, 1.11, 4.83), IRON, .21)
            _pin(m, s*66, -28.11, z+2.38)
        m.block((s*77.2, 22.5, 75), (8, 10, h-75), WOOD, .85)
        for z in (91, 211):
            m.block((s*77.2, 22.5, z), (8.86, 11, 2.8), BRASS, .43)
    m.block((0, 20, 208), (w, 10.8, 14.5), WOOD, .92)
    m.block((0, 20, 221), (w-7, 12, 3.46), CLAY, .43)
    m.block((0, 21, 96), (151, 7.7, 7.5), WOOD, .58)
    for s in SIDES:
        for z in (99.6, 214.46):
            _pin(m, s*77, 14.7 if z > 120 else 17.55, z, radius=1.19)
    _hanging_tray(m, -32.5, 151, 38.5, True)
    _hanging_tray(m, 40, 164, 25.4, False)

    # A row of bound split-bamboo mats below the fine tray. Keep the
    # two work surfaces on either side of the merchandiser distinct.
    for j, height in enumerate((30, 42, 38)):
        x = 21.8 + j*17
        m.spin((x, -7, 76), (15, 15, height),
               [(.92, 0), (1, .04), (1, .98), (.95, 1), (.48, 1), (.45, .71)], CANE, 16)
        for level in (.36, .69):
            _ring(m, (x, -7, 76+height*level), 7.51, 2.6, .9, BLUE, 16)
    m.hulls.extend([((0, 0, 0), (w, d, 76)), ((0, 11.74, 76), (163, 32, 154))])


def _bench(m):
    """Through-tenoned bench. Carry spare split stock on the lower tray."""
    w, d, h = m.size
    m.block((0, 0, h-7.4), (w, d, 7.4), WOOD, 1.25)
    for s in SIDES:
        m.block((s*63, 0, 0), (14, 78, 8), WOOD, .94)
        m.block((s*63, 0, h-14.5), (16.14, 82, 7.3), WOOD, .87)
        for t in SIDES:
            m.block((s*63, t*29, 7.68), (10.8, 10.4, 56), WOOD, .97)
            m.block((s*63, t*29, 9), (11.31, 11, 2.64), IRON, .36)
            m.block((s*63, t*29, 54.66), (11.41, 11.27, 1.22), BRASS, .22)
            m.block((s*63, t*29, 58.56), (11.36, 11.22, .85), BRASS, .16)
            for z in (22, 51):
                _pin(m, s*63, t*34.22, z, IRON, .89)
        m.block((0, s*25.8, 16), (151, 6.45, 10.34), WOOD, .73)
        m.block((0, s*32, 57.58), (116.55, 5.35, 12.95), WOOD, .63)
        for x in (-71.75, 71.75):
            m.block((x, s*25.8, 14.05), (2.53, 8.4, 14.06), WOOD, .38)
        # Sunken end straps. The broad bearing face itself stays level.
        m.block((0, s*(d/2-.43), 72.46), (w-4.6, 1.29, 2.81), 15, .26)
        for x in (-76, -63, 63, 76):
            _pin(m, x, s*(d/2-.13), 73.77)
        m.block((s*63, 0, 17.6), (8, 59, 8.2), WOOD)
    # Long split stock rests above the low shaving drawers. Their faces
    # sit just outside the stretchers and clear of the cloth and end keys.
    m.block((0, 0, 26.16), (115.9, 75, 3.36), WOOD)
    m.block((0, 0, 8.08), (115.9, 73.55, 3.86), WOOD)
    for s in SIDES:
        m.block((s*28.45, 0, 11.8), (56.42, 42.6, 14.48), WOOD)
        m.block((s*28.45, -24.55, 11.87), (55.36, 10.38, 4.03), WOOD)
        m.block((s*28.45, -31.66, 11.62), (56.22, 4.12, 14.72), WOOD, .49)
        _pull(m, s*28.45, -33.8, 21.24)
        m.block((s*57.6, 0, 10), (1.85, 74, 17.22), WOOD)
    for s in SIDES:
        m.block((0, s*29, 29), (113.9, 3.17, 6.53), WOOD)

    # Curved offcuts. Two cords gather the narrow ends while the long
    # strips spring apart. Keep the edge clear for the weaver's knees.
    for j in range(5):
        for k in range(7):
            z = 29.88+j*.91
            y = -17+k*4.78
            r = 41+9*sin(j*3.6+k*4.37)
            path = [(-49.38+3*sin(k), y, z+.24*j), (-32, y, z), (12, y, z),
                    (26, y, z+.62*j), (r, y+.44*j, z+j*(1.25+.24*k))]
            _strap(m, path, (0, 1, 0), 4.35, .93, j+2*k)
    for x in (-30.8, 10.8):
        _strap(m, [(x, -19.47, 29.4), (x, -19.47, 33.55), (x, -18.4, 34.13),
                   (x, 13.6, 34.13), (x, 14.11, 33.73), (x, 14.11, 29.4)],
               (1, 0, 0), 4.22, .42, fabric=BLUE)
    # Handhold beside the shallow tool drawer. Two pins fasten a linen
    # strip over the rail where the worker wipes the wet ends.
    m.block((27, -2, 42.96), (54, 58, 15.6), WOOD)
    m.block((27, -31.52, 44.18), (50.86, 2.88, 12.72), WOOD, .46)
    _pull(m, 27, -33.08, 52.38)
    for j in range(2):
        _strap(m, [(-32, -29, 66), (-32, -36, 62), (-32, -37-j*.58, 54),
                   (-32, -38-j*.58, 41-j*2), (-32, -37.6-j*.58, 31-j*4)],
               (1, 0, 0), 24.8, .76, fabric=LINEN if j == 0 else BLUE)
    for x in (-41, -23):
        m.cord([(x, -31, 61), (x, -37.7, 61)], .89, BRASS, 10)
    m.hulls.extend([((0, 0, 0), (138, 66, 63.5)), ((0, 0, 63.5), (w, d, h-63.5))])


def _culm(m, foot, height, delta, radius, band):
    """A hollow length of bamboo. Leave the cut, darker inner wall visible."""
    x, y, z = foot
    sides = 10
    def ring(level, r):
        f = level/height
        cx = x+delta[0]*f*f
        cy = y+delta[1]*f*f
        return [(cx+r*cos(tau*k/sides), cy+r*sin(tau*k/sides), z+level) for k in range(sides)]
    lengths = (0, height*.3, height*.56, height*.77, height*.92, height)
    _cane(m, [ring(t, radius*(1-.16*t/height)) for t in lengths], band)
    # Annular cut surface and shadow inside the open end. Each lip is
    # offset by a different length from the highest node.
    m.loft([ring(height-.2, .84*radius), ring(height+1.8, .84*radius),
            ring(height+1.8, .58*radius), ring(height+.1, .58*radius)], CORD, True)
    m.loft([ring(height-.1, .61*radius), ring(height+.15, .61*radius)], WOOD)
    for i in range(1, 6):
        t = i*30.4 + 4*sin(band*.36)
        if t > height-5:
            break
        r = radius*(1-.16*t/height)
        _cane(m, [ring(t-.82, r-.1), ring(t-.26, r+.35),
                  ring(t+.42, r+.29), ring(t+.97, r-.1)], band+3)


def _cradle(m):
    """Two bunches of green and cured cane in a slatted seasoning stand."""
    w, d, _ = m.size
    m.block((0, 0, 7.7), (w-6, d-6, 4.36), WOOD, .71)
    for s in SIDES:
        for t in SIDES:
            m.block((s*29, t*31, 0), (6, 6, 70), WOOD, .66)
            m.block((s*29, t*31, 3.5), (6.46, 6.46, 2.38), IRON, .39)
        for j in range(-3, 4):
            m.block((j*7.8, s*32, 9), (5.5, 2.67, 56), WOOD, .43)
            m.block((s*30, j*8.3, 9), (2.67, 6, 56), WOOD, .48)
        for z in (11, 58):
            m.block((0, s*33, z), (w, 5.76, 7.51), WOOD)
            m.block((s*31, 0, z), (5.76, d-8, 7.51), WOOD)
        for j in range(-3, 4):
            _pin(m, j*7.8, -35.78, 14.6 if s < 0 else 61.2, BRASS, .79)
    for side in SIDES:
        x, y = side*11.82, side*11.62
        for i in range(7):
            a = tau*i/6
            scale = 0 if i == 6 else 8.48
            start = (x+scale*cos(a), y+scale*sin(a), 12.05)
            h = 170 + 15.8*sin(i*3.38+side*.31) + 16*side
            _culm(m, start, h, (1.25*side+scale*.64*cos(a), scale*.57*sin(a)),
                  3.85+.24*sin(i*3), i+side)
        for z in (41, 85):
            r = 12.39 if z == 41 else 13.52
            _ring(m, (x, y, z), r, 6.7, 1.14, BLUE if side == 1 else LINEN, 20)
            for t in SIDES:
                _ring(m, (x, y, z+t*2.21), r+.63, .58, .54, CLAY, 20)
    m.hulls.extend([((0, 0, 0), (66, 70, 68)), ((0, 0, 68), (52, 52, 121))])


BUILDERS = {
    "SM_Int_Furniture_55": _bench,
    "SM_Int_Furniture_56": _cradle,
    "SM_Int_Furniture_54": _sieve_rack,
    "SM_Int_Furniture_52": _counter,
    "SM_Int_Furniture_53": _return_case,
    "SM_Int_Decor_49": lambda m: _basket(m, unfinished=True),
    "SM_Int_Decor_50": _spices,
    "SM_Int_Decor_51": _tea_case,
    "SM_Int_Decor_52": _tools,
    "SM_Int_Decor_53": lambda m: _basket(m, unfinished=False),
}
