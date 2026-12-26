"""Walking equipment for Shuangjin's inspection yard and Lantern Street (09–16)."""

from math import cos, pi, sin, tau


BRONZE = 'brass:967041'
EDGE = 'brass:C49A5E'
PATINA = 'brass:655737'
IRON = 'iron:46494B'
HIDE = 'leather:53372A'
WALNUT = 'wood:623C28'
CANE = 'bamboo:BB8B50'
INK = 'lacquer:242526'
RED = 'lacquer:913D29'
KNOT = 'cord:933E2E'
TWINE = 'cord:B39568'
JADE = 'jade:618C78'
FACE = (pi / 2, 0, 0)


def _frame(origin, tilt=0):
    """Work along a canted shaft, +z towards its grip."""
    ox, oy, oz = origin
    c, s = cos(tilt), sin(tilt)

    def point(x, y, z):
        return ox + x*c + z*s, oy + y, oz + z*c - x*s

    return point


def _loft(m, name, mat, rows, smooth=True):
    """Join CCW sections. Each end must be star-shaped about its centroid."""
    n = len(rows[0])
    verts = [v for row in rows for v in row]
    faces = []
    for start in range(0, len(verts) - n, n):
        for j in range(n):
            a, b = start + j, start + (j+1) % n
            faces.append((a, b, b+n, a+n))
    for start, step in ((0, -1), (len(verts)-n, 1)):
        centre = len(verts)
        verts.append(tuple(sum(axis)/n for axis in zip(*verts[start:start+n])))
        faces.extend((centre, start+j, start+(j+step) % n) for j in range(n))
    m.mesh(name, mat, verts, faces, smooth=smooth)


def _oval(m, name, mat, point, sections, n=12):
    # Each section is height, width radius, depth radius, lateral displacement.
    angles = [tau*j/n for j in range(n)]
    _loft(m, name, mat, [
        [point(dx + rx*cos(t), ry*sin(t), z) for t in angles]
        for z, rx, ry, dx in sections])


def _stud(m, pos, mat=EDGE, r=.004):
    m.ellipsoid('Peened stud', mat, pos, (r, r*.55, r), seg=8, rings=4)


def _tab(m, x=0, mat=HIDE):
    # A folded tongue with a stitched return over the top of the belt.
    m.box('Belt tongue', mat, (x, -.005, -.005), (.025, .010, .103), .003)
    m.box('Turned leather', mat, (x, .002, .044), (.025, .022, .007), .003)
    m.box('Keeper', BRONZE, (x, -.010, -.026), (.026, .004, .008), .001)
    m.box('Tongue return', mat, (x, -.012, -.046), (.018, .011, .020), .003)
    _stud(m, (x, -.010, .024))
    m.ring('Hanger', BRONZE, (x, -.014, -.054), .013, .0026, 16, 6, FACE)


def _drop(m, x, y, z, mat=KNOT):
    """Silk brush bound below a bead, with a few split ends."""
    m.ellipsoid('Bead', JADE, (x, y, z), (.009, .009, .011), 10, 6)
    m.lathe('Silk skirt', mat, (x, y, z),
            [(.012, -.074), (.011, -.060), (.006, -.023),
             (.008, -.018), (.005, -.009)], 12)
    m.lathe('Tassel winding', EDGE, (x, y, z), [(.007, -.026), (.007, -.021)], 10)
    for j in range(6):
        t = j*tau/6
        m.tube('Split thread', mat,
               [(x+r*cos(t), y+r*sin(t), z+h) for r, h in
                ((.005, -.024), (.010, -.057), (.012, -.074-.002*(j % 3)))],
               [.0014, .002, .0014], 5)


def yamen_plaque(m):
    """Shared two-crossing insignia for both the constable and headland watch."""
    m.anchor('belt_r')
    _tab(m, mat='leather:302D28')
    z = -.116

    def casting(name, mat, outline, y, depth):
        _loft(m, name, mat, [
            [(x*k, y+offset, z+h*k) for x, h in reversed(outline)]
            for k, offset in ((.96, 0), (1, -.0014), (1, -depth+.001), (.94, -depth))
        ], smooth=False)

    # Clockwise pattern in XZ, reversed at casting. Cut in at each shoulder.
    quarter = [(0, .050), (.014, .050), (.019, .043), (.028, .041),
               (.028, .034), (.034, .029), (.034, 0)]
    side = quarter + [(x, -h) for x, h in reversed(quarter[:-1])]
    rim = side + [(-x, h) for x, h in reversed(side[1:-1])]
    casting('Scalloped warrant', BRONZE, rim, -.012, .010)
    diamond = [(0, .041), (.029, 0), (0, -.041), (-.029, 0)]
    casting('Burnished lozenge', EDGE, diamond, -.0215, .004)
    casting('Inlaid field', INK, [(x*.88, h*.88) for x, h in diamond], -.025, .0035)
    for h in (-.006, .006):
        m.tube('Crossing wave', EDGE,
               [(.003*j, -.0288, z+h+.003*sin(pi*j/4)) for j in range(-5, 6)],
               .00155, 6)
    for s in (-1, 1):
        for h in (-.027, .027):
            _stud(m, (s*.022, -.022, z+h), r=.0026)
    m.ring('Warrant eye', EDGE, (0, -.016, -.069), .007, .002, 12, 6, (0, pi/2, 0))
    m.tube('Stone thread', KNOT, [(0, -.017, -.164), (0, -.017, -.195)], .0028)
    m.ellipsoid('River jade', JADE, (0, -.017, -.182), (.010, .009, .013), 12, 7)
    m.lathe('Bead cap', EDGE, (0, -.017, -.194), [(.003, -.002), (.007, .003)], 10)


def _back_loop(m, p, h, tilt, rx, ry, y):
    """Laced saddle between the harness and a long load."""
    m.box('Saddle', HIDE, p(0, -y*.57, h), (rx*2+.022, y*.94, .052), .005, (0, tilt, 0))
    _oval(m, 'Hide cinch', HIDE, p, [(h+d, rx, ry, 0) for d in (-.020, .020)])
    for d in (-.014, .014):
        _oval(m, 'Cinch piping', TWINE, p, [
            (h+d+k, rx+.001, ry+.001, 0) for k in (-.0013, .0013)])
    _stud(m, p(0, ry, h))


def _weapon(m, saber):
    """A curved, edge-down dao and a straight double-edged jian, both in wood."""
    m.anchor('hip_l' if saber else 'back')
    tilt = -.95 if saber else -.54
    p = _frame((-.080, -.029, -.058) if saber else (-.150, .044, .134), tilt)
    length = .717 if saber else .793
    metal = IRON if saber else PATINA
    dye = 'lacquer:222D34' if saber else 'lacquer:573428'

    def section(t, extra=0):
        # The widening sweep on the last third of the dao is echoed by its shoe.
        x = .071*t**2.7 if saber else 0
        width = .024-.004*t+.003*t**3 if saber else .024-.009*t
        return -length*t, width+extra, .013-.003*t+extra, x

    _oval(m, 'Lacquered scabbard', dye, p, [section(i/10) for i in range(10, -1, -1)])
    for sign in (-1, 1):
        line = [p(dx, sign*ry, z) for z, rx, ry, dx in (section(i/10) for i in range(11))]
        m.tube('Scabbard ridge', metal, line, .0018, 6)
    z, rx, ry, x = section(1)
    _oval(m, 'Rounded chape', metal, p, [
        (z-.014, .006, .006, x+.003), (z-.009, rx*.76, ry, x+.002),
        section(1, .002), section(.94, .002)])
    for t in (.94, .928, .050, .013):
        _oval(m, 'Bright lip', EDGE, p, [section(t, .003), section(t-.006, .003)])
    _oval(m, 'Throat', metal, p, [section(.05, .002), section(0, .002)])
    for sign in (-1, 1):
        _stud(m, p(x-.006 if saber else x, sign*(ry+.002), z+.017), r=.005)

    if saber:
        # Two suspension points carry the scabbard at a rake behind the elbow.
        for t, bx in ((.108, -.038), (.283, .047)):
            z, rx, ry, x = section(t, .002)
            _oval(m, 'Hanger band', BRONZE, p, [section(t+.01, .002), section(t-.01, .002)])
            eye = p(x+rx+.005, 0, z)
            m.ring('Baldric eye', EDGE, eye, .009, .0023, 12, 6, FACE)
            # Both keepers straddle the convex sash. Fold the ends around
            # its edges and close the return behind the belt at each hip offset.
            path = [(.029, -.040, 0, -1), (.003, -.040, 0, -1),
                    (-.004, -.037, -.707, -.707), (-.007, -.030, -1, 0),
                    (-.007, .030, -1, 0), (-.004, .037, -.707, .707),
                    (.003, .040, 0, 1), (.029, .040, 0, 1),
                    (.036, .037, .707, .707), (.039, .030, 1, 0),
                    (.039, -.030, 1, 0), (.036, -.037, .707, -.707)]
            profile = [(-.012, -.002), (-.010, -.004), (.010, -.004),
                       (.012, -.002), (.012, .002), (.010, .004),
                       (-.010, .004), (-.012, .002)]
            m.grid('Belt staple', HIDE,
                   [[(bx+dx, y+ny*d, h+nz*d) for dx, d in profile]
                    for y, h, ny, nz in path], closed=True, loop=True, reverse=True)
            _stud(m, (bx, -.011, .020))
            m.tube('Saber sling', HIDE, [(bx, -.009, -.018),
                   (bx, -.022, -.050), (eye[0], eye[1], eye[2]+.008)], .006)
        _oval(m, 'Dish guard', metal, p, [
            (-.004, .045, .024, 0), (.003, .043, .023, 0),
            (.006, .029, .019, 0), (.012, .019, .015, 0)], 18)
        _oval(m, 'Dish welt', EDGE, p, [(-.005, .046, .025, 0), (0, .046, .025, 0)], 18)
    else:
        for h in (-.165, -.457):
            _back_loop(m, p, h, tilt, .025, .016, .044)
        # Swept, downslope quillons with a raised central lozenge on both faces.
        _oval(m, 'Guard seat', BRONZE, p, [
            (-.009, .024, .016, 0), (.007, .035, .019, 0), (.023, .016, .013, 0)])
        for s in (-1, 1):
            m.tube('Returning wing', BRONZE,
                   [p(s*x, 0, h) for x, h in ((.014, .006), (.033, .003),
                    (.047, -.010), (.059, -.014))], [.014, .012, .009, .006], 10)
            m.ellipsoid('Quillon stop', EDGE, p(s*.057, 0, -.014), (.007, .008, .009), 10, 5)
            m.box('Guard inset', JADE, p(0, s*.018, .005), (.016, .005, .016),
                  .002, (0, tilt+pi/4, 0))

    _oval(m, 'Bound hilt', 'cord:303532' if saber else 'cord:754434', p, [
        (.009, .016, .014, 0), (.077, .014, .012, 0), (.173, .016, .014, 0)])
    for s in (-1, 1):
        points = []
        for j in range(81):
            t = j/80
            a = s*t*8*tau
            r = .014+.003*abs(t-.45)
            points.append(p(r*cos(a), (r-.002)*sin(a), .022+.138*t))
        m.tube('Crossed braid', 'cord:6A6350' if saber else TWINE, points, .0019, 5)
    for h in (.013, .160):
        _oval(m, 'Grip ferrule', EDGE, p, [(h, .017, .015, 0), (h+.010, .017, .015, 0)])
    _oval(m, 'Flared pommel', BRONZE, p, [
        (.170, .015, .014, 0), (.184, .025, .017, 0),
        (.193, .024, .017, 0), (.197, .019, .014, 0)])
    for s in (-1, 1):
        _stud(m, p(0, s*.017, .186), JADE if not saber else EDGE, .0055)
    if not saber:
        m.ring('Cord eye', EDGE, p(0, 0, .202), .008, .002, 12, 6, FACE)
        x, y, z = p(-.026, .016, .127)
        for s in (-1, 1):
            m.tube('Looped guild silk', KNOT, [p(0, 0, .209), p(-.018, .014, .193),
                   (x+s*.004, y, z), (x+s*.018, y, z-.011), (x+s*.013, y, z-.021),
                   (x-s*.006, y+.003*s, z-.010), (x, y, z-.037)], .003, 6)
        _drop(m, x, y, z-.038)
    else:
        yamen_plaque(m)


def _scales(m):
    m.anchor('back')
    tilt = -.66
    p = _frame((.026, .055, -.145), tilt)
    m.tube('Steelyard', WALNUT, [p(0, 0, -.276), p(0, 0, .286)], [.009, .015], 14)
    for h in (-.267, .207, .246, .278):
        r = .013 if h < 0 else .017
        m.tube('Scale ferrule', BRONZE, [p(0, 0, h-.011), p(0, 0, h+.011)], r, 12)
        m.tube('Ferrule edge', EDGE, [p(0, 0, h+.007), p(0, 0, h+.010)], r+.001, 12)
    # Inlaid graduation ticks on the outward face, every fifth mark longer.
    for j in range(26):
        h = .172-.016*j
        m.box('Graduation', EDGE, p(0, .012+.010*h, h),
              (.018 if j % 5 == 0 else .009, .002, .0025), rot=(0, tilt, 0))
    for h in (.125, -.093):
        _back_loop(m, p, h, tilt, .016, .016, .055)
    for h in (.207, .246, -.177):
        m.ring('Balance loop', BRONZE, p(0, .009 if h < 0 else .003, h),
               .021, .003, 14, 6, (0, tilt, 0))
    m.tube('Lift loop', HIDE, [p(.016, .010, .207), p(.045, .015, .23),
           p(.074, .009, .222), p(.085, .008, .197), p(.056, .009, .184),
           p(.014, -.006, .207)], .005)

    # The pan travels tipped up, bowl facing away from the coat.
    centre = (-.098, .031, -.215)
    rot = (-1.39, 0, 0)
    m.lathe('Hammered pan', 'brass:A87D49', centre,
            [(.036, 0), (.057, .005), (.078, .015), (.097, .032),
             (.098, .036), (.094, .036), (.076, .019), (.055, .009), (.034, .004)],
            32, rot)
    m.ring('Rolled rim', EDGE, (-.098, .0664, -.2085), .097, .0035, 32, 6, rot)
    m.ring('Pan foot', PATINA, centre, .038, .003, 20, 5, rot)
    apex = p(0, .045, .227)
    m.tube('Load hook', IRON, [p(0, .018, .246), p(0, .041, .246),
           apex, p(0, .033, .223), p(0, .025, .228)], .004)
    for j in range(3):
        t = tau*j/3+.38
        end = (-.098+.097*cos(t), .0664+.0174*sin(t), -.2085-.0954*sin(t))
        m.ellipsoid('Pan lug', PATINA, end, (.007, .006, .007), 8, 4)
        m.tube('Pan sling', TWINE, [apex, end], .0025, 6)

    x, y, z = p(0, .030, -.177)
    m.tube('Weight tether', KNOT, [(x, y, z), (x, y, z-.060)], .004)
    m.ring('Weight eye', BRONZE, (x, y, z-.067), .012, .004, 14, 6, FACE)
    m.lathe('Bell weight', PATINA, (x, y, z-.077),
            [(.031, -.077), (.035, -.072), (.035, -.064), (.028, -.050),
             (.017, -.010), (.017, -.004), (.013, 0)], 16)
    for h, r in ((-.064, .035), (-.012, .018)):
        m.ring('Weight band', EDGE, (x, y, z-.077+h), r, .0024, 16, 5)


def _scribe(m):
    m.anchor('belt_r')
    _tab(m)
    axis = (0, -.031, -.121)
    m.lathe('Bamboo brush keeper', 'bamboo:956334', axis, [
        (.018, -.121), (.021, -.116), (.021, -.027), (.023, -.023),
        (.021, -.018), (.021, .088)], 18)
    m.lathe('Lacquer hood', INK, axis, [
        (.023, .062), (.023, .109), (.020, .116), (.015, .118)], 18)
    for h, r, mat in ((-.115, .022, INK), (-.100, .0215, BRONZE),
                      (.060, .024, RED), (.072, .024, EDGE), (.109, .0235, BRONZE)):
        m.lathe('Case hoop', mat, axis, [(r, h-.003), (r, h+.003)], 16)
    for h in (-.042, -.054):
        m.ring('Case winding', KNOT, (0, -.031, h), .024, .0028, 16, 6)
    m.tube('Seal loop', KNOT, [(-.014, -.051, -.043), (.023, -.052, -.063),
           (.043, -.039, -.111), (.029, -.032, -.061), (.018, -.044, -.045)], .0025)
    m.box('Seal stone', 'stone:95A187', (.043, -.039, -.137), (.030, .028, .045), .003)
    m.box('Seal paste stain', RED, (.043, -.039, -.159), (.029, .027, .004), .001)
    m.ring('Carved seal loop', JADE, (.043, -.039, -.111), .009, .004, 14, 6, FACE)

    m.anchor('belt_l')
    _tab(m)
    for x, h, r, paper in ((-.018, .015, .019, 'paper:DBCAA4'),
                           (.017, -.009, .015, 'paper:C1A47A')):
        y = -.029
        m.lathe('Rolled manifest', paper, (x, y, h), [
            (r, -.224), (r, -.012), (r-.002, -.011), (r-.002, -.022),
            (.006, -.022), (.006, -.013)], 16)
        # The exposed top edge winds inward around the reed.
        m.tube('Paper coil', paper, [
            (x+(r-.002-.00017*j)*cos(j*pi/6), y+(r-.002-.00017*j)*sin(j*pi/6), h-.013)
            for j in range(42)], .00115, 5)
        m.tube('Scroll reed', CANE, [(x, y, h-.229), (x, y, h-.009)], .005, 8)
        m.box('Overlapping edge', paper, (x+.003, y-r, h-.118),
              (.008, .0016, .208), .0006)
    for h, mat in ((-.055, HIDE), (-.066, HIDE), (-.157, KNOT), (-.163, KNOT)):
        m.tube('Document tie', mat, [(.037*cos(tau*j/16), -.029+.021*sin(tau*j/16), h)
               for j in range(16)], .005 if mat == HIDE else .003, 6, True)
    m.ellipsoid('Wax seal', RED, (0, -.051, -.159), (.014, .005, .012), 12, 5)


def _broker(m):
    # Carried on its short end. A working two-five frame with seven rods.
    m.anchor('belt_l')
    _tab(m)
    tilt = pi/2-.08
    p = _frame((.008, -.025, -.158), tilt)
    rot = (0, tilt, 0)
    for s in (-1, 1):
        m.box('Abacus stile', WALNUT, p(s*.089, 0, 0), (.014, .025, .144), .003, rot)
        m.box('Abacus rail', WALNUT, p(0, 0, s*.066), (.165, .025, .012), .002, rot)
        for q in (-1, 1):
            m.box('Corner shoe', BRONZE, p(s*.085, -.012, q*.061), (.022, .005, .022), .002, rot)
            _stud(m, p(s*.088, -.014, q*.064), r=.003)
    m.box('Reckoning bar', INK, p(0, 0, .017), (.167, .024, .009), .0015, rot)
    for j, digit in enumerate((0, 1, 9, 3, 0, 8, 6)):
        x = .023*(j-3)
        m.tube('Reed rod', CANE, [p(x, 0, -.062), p(x, 0, .062)], .0024, 6)
        if j % 3 == 0:
            _stud(m, p(x, -.012, .017), r=.002)
        for k in range(7):
            if k < 5:
                h = .007-.0108*k-(.018 if k >= digit % 5 else 0)
            else:
                h = .027+.0108*(k-5)+(.016 if k-5 >= digit//5 else 0)
            mat = RED if j == 3 else 'wood:442720'
            m.lathe('Counting bead', mat, p(x, 0, h),
                    [(.006, -.0049), (.0106, 0), (.006, .0049)], 8, rot)
    m.anchor('belt_r')
    _tab(m)
    m.box('Folded account', 'paper:D7BB8A', (0, -.022, -.132), (.087, .018, .151), .003)
    for y in (-.011, -.032):
        m.box('Indigo covers', 'cloth:3C4A4B', (0, y, -.132), (.091, .004, .156), .001)
    for h in (-.072, -.101, -.130, -.159, -.188):
        m.tube('Ledger stitch', TWINE, [(-.035, -.034, h), (-.046, -.034, h),
               (-.046, -.009, h), (-.035, -.009, h)], .0018, 5)
    # Matched bamboo tally halves, the notches align when rejoined.
    for x in (-.007, .014):
        m.box('Tally half', CANE, (x, -.037, -.128), (.020, .007, .129), .002)
        for h in (-.079, -.086, -.099):
            m.box('Cut tally', WALNUT, (x, -.0405, h), (.019, .001, .002))
    for h in (-.118, -.126):
        m.tube('Tally cord', KNOT, [(-.046, -.009, h), (-.046, -.035, h),
               (-.018, -.041, h), (.024, -.041, h), (.046, -.035, h),
               (.046, -.009, h)], .0028, 6, True)
    m.ellipsoid('Seal clay', RED, (.002, -.043, -.122), (.014, .005, .014), 10, 5)


def _drape(m, mat, x, y, top, width, length, stripe):
    """A doubled strip gathered through a hanger, opening into a rippled hem."""
    n = 16

    def row(t, offset):
        pts = []
        for j in range(n+1):
            u = 2*j/n-1
            px = x+width*((.15+.35*t**.4)*u+.065*sin(t*pi))
            py = y-.019*sin(t*pi*.8)+width*(.038+.045*t)*sin(3*pi*u+.9*t)
            pz = top-t*length+width*t*t*(.095*u+.017*sin(3*pi*u))
            pts.append((px, py+offset, pz))
        return pts

    rows = [row(t, 0) for t in (1, .92, .83, .65, .41, .20, .075, 0)]
    verts = [pt for r in rows for pt in r]
    size = len(verts)
    verts += [(a, b+.003, c) for a, b, c in verts]
    faces = []
    for k in range(len(rows)-1):
        for j in range(n):
            i = k*(n+1)+j
            face = (i, i+1, i+n+2, i+n+1)
            faces.extend((face, tuple(v+size for v in reversed(face))))
    boundary = (list(range(n)) + list(range(n, size-1, n+1)) +
                list(range(size-1, size-n-1, -1)) + list(range(size-n-1, 0, -n-1)))
    for a, b in zip(boundary, boundary[1:]+boundary[:1]):
        faces.append((b, a, a+size, b+size))
    m.mesh('Hanging folds', mat, verts, faces)
    for t in (.92, .97):
        m.tube('Woven border', stripe, row(t, -.0006), .0015, 5)


def _host(m):
    m.anchor('belt_r')
    _tab(m)
    porcelain, blue = 'ceramic:DFDECF', 'ceramic:314F77'
    y, z = -.076, -.200
    centre = (0, y, z)
    m.lathe('Porcelain belly', porcelain, centre, [
        (.031, -.054), (.035, -.052), (.035, -.046), (.049, -.040), (.061, -.027),
        (.066, -.012), (.066, .003), (.061, .019), (.053, .030),
        (.040, .041), (.036, .043), (.037, .049)], 28)
    m.lathe('Domed cover', porcelain, centre, [
        (.039, .049), (.042, .052), (.041, .055), (.027, .062), (.010, .065)], 24)
    m.lathe('Lid finial', blue, centre,
            [(.008, .064), (.006, .069), (.011, .075), (.010, .079), (.005, .083)], 14)
    for r, h in ((.035, -.049), (.061, -.027), (.063, -.022), (.061, .019),
                 (.037, .047), (.041, .054)):
        m.ring('Underglaze line', blue, (0, y, z+h), r, .00155, 24, 5)
    # Repeated cobalt water leaves follow the curve of the porcelain.
    for j in range(10):
        a = tau*j/10
        for s in (-1, 1):
            leaf = [(r*cos(a+s*u), y+r*sin(a+s*u), z+h) for r, u, h in
                    ((.064, 0, -.019), (.066, .105, -.011), (.066, .138, 0),
                     (.064, .104, .009), (.062, 0, .016))]
            m.tube('Water leaf', blue, leaf, [.0013, .002, .0036, .0019, .001], 5)
    # Swansneck spout. The lip turns back down inside to a recessed dark well.
    rows = []
    for x, h, r, a in ((.047, -.012, .023, 1.3), (.067, -.006, .019, 1.1),
                       (.080, .005, .014, .66), (.089, .024, .011, .42),
                       (.096, .039, .009, .56), (.104, .049, .011, .91),
                       (.107, .051, .012, 1.02), (.107, .051, .0085, 1.02),
                       (.101, .047, .0075, .91)):
        rows.append([(x+r*cos(t)*cos(a), y+r*sin(t), z+h-r*cos(t)*sin(a))
                     for t in (tau*k/14 for k in range(14))])
    _loft(m, 'Pouring lip', porcelain, rows)
    m.tube('Spout well', 'ceramic:243148', [(.101, y, z+.047), (.102, y, z+.0477)], .0074, 14)
    for s in (-1, 1):
        m.ring('Bail lug', blue, (s*.049, y, z+.035), .010, .0045, 14, 6, FACE)
    handle = [(.053*cos(t), y+.062*sin(t), z+.035+.101*sin(t))
              for t in (pi*j/18 for j in range(19))]
    m.tube('Bent cane bail', CANE, handle, .0055, 9)
    m.tube('Bound grip', 'cord:785336', handle[6:13], .0075, 9)
    for s in (-1, 1):
        m.tube('Bail binding', TWINE, [(s*.053, y-.006, z+.035),
               (s*.051, y+.006, z+.035), (s*.052, y+.012, z+.054)], .004, 6)
    m.anchor('belt_l')
    _tab(m, mat='cloth:59615D')
    _drape(m, 'hemp:D3BF9A', 0, -.017, -.057, .092, .236, 'sash')


def _lantern(m):
    m.anchor('back')
    # Carry the paper clear of the left sleeve, opposite the shears. Both
    # feet of the braced cane arm stay on the back for seats.fit().
    x, y, z = .337, .154, -.142
    for h in (.053, -.048):
        m.box('Bail hook', HIDE, (0, .010, h), (.078, .026, .044), .005)
        for side in (-1, 1):
            _stud(m, (side*.028, .023, h))
    m.tube('Bent cane arm', CANE, [(0, .015, .053), (.055, .059, .073),
           (.143, .104, .086), (.248, y, .086), (x+.018, y, .086)], .012, 10)
    m.tube('Cane brace', WALNUT, [(0, .016, -.048), (.110, .085, .003),
           (.248, y, .086)], .009, 9)
    m.tube('Arm lashing', TWINE, [(.240, y-.003, .086), (.259, y, .086)], .014, 10)
    m.ring('Bail keeper', BRONZE, (x, y, .074), .023, .004, 16, 7, (0, pi/2, 0))
    # Folded concertina paper, compressed between nesting lacquer rims.
    profile = []
    for j in range(21):
        t = j/20
        profile.append((.076+.014*sin(pi*t)+.006*(j % 2), .129*(t-.5)))
    m.lathe('Oiled pleats', 'paper:B75132', (x, y, z), profile, 24)
    for j in range(12):
        a = tau*j/12
        rib = [(x+(r+.001)*cos(a), y+(r+.001)*sin(a), z+h) for r, h in profile[1::2]]
        rib = [(x+.079*cos(a), y+.079*sin(a), z-.066)] + rib
        rib.append((x+.079*cos(a), y+.079*sin(a), z+.066))
        m.tube('Split cane rib', 'bamboo:B8753A', rib, .0018, 5)
    for s in (-1, 1):
        h = z+s*.071
        m.lathe('Nesting hoop', INK, (x, y, h),
                [(.079, -.009), (.083, -.006), (.083, .006), (.079, .009)], 24)
        m.ring('Binding wire', BRONZE, (x, y, h), .083, .002, 24, 5)
        m.lathe('Vented end', RED, (x, y, h+s*.012),
                [(.058, -.006), (.062, -.002), (.062, .002), (.058, .006)], 18)
        m.tube('Vent shade', INK, [(x, y, h+s*.017), (x, y, h+s*.019)], .048, 18)
        for j in (-1, 0, 1):
            m.box('Vent slat', WALNUT, (x, y+j*.023, h+s*.019),
                  (.107, .006, .004), .001)
        m.ring('Lantern lug', BRONZE, (x+s*.077, y, z+.082), .011, .003, 12, 6, FACE)
    handle = [(x+.081*cos(t), y, z+.082+.119*sin(t))
              for t in (pi*j/18 for j in range(19))]
    m.tube('Folding bail', IRON, handle, .004, 8)
    m.tube('Bail grip', CANE, handle[6:13], .008, 10)
    m.tube('Festival tie', KNOT, [(x, y, z-.087), (x, y, z-.129)], .0035)
    _drop(m, x, y, z-.130)

    m.anchor('belt_r')
    _tab(m)
    # Low tool sheath. The scissors are closed, points covered by leather.
    m.box('Tool sheath', HIDE, (0, -.023, -.145), (.083, .036, .160), .013)
    m.box('Reinforced mouth', 'leather:795238', (0, -.023, -.082), (.087, .040, .024), .005)
    for s in (-1, 1):
        _stud(m, (s*.033, -.043, -.083), r=.003)
        m.tube('Scissor shank', IRON, [(.014-s*.012, -.026, -.087),
               (.014, -.026, -.056), (.014+s*.016, -.026, -.031)], .004, 6)
        m.ring('Scissor bow', IRON, (.014+s*.014, -.026, -.017), .013, .003,
               14, 6, FACE)
    _stud(m, (.014, -.030, -.056), r=.005)
    m.lathe('Burnisher handle', CANE, (-.024, -.025, -.067),
            [(.007, -.009), (.009, .016), (.012, .049), (.011, .060), (.006, .064)], 12)
    m.ring('Haft wire', BRONZE, (-.024, -.025, -.046), .010, .002, 12, 5)
    m.tube('Welt', 'leather:986A43', [(-.034, -.038, -.091), (-.034, -.038, -.203),
           (-.025, -.038, -.217), (.025, -.038, -.217), (.034, -.038, -.203),
           (.034, -.038, -.091)], .0022, 6)


def _instructor(m):
    m.anchor('back')
    tilt = -.323
    p = _frame((-.054, .045, 0), tilt)
    m.lathe('Waxed ash staff', 'wood:825232', p(0, 0, 0), [
        (.014, -1.211), (.0165, -1.125), (.018, -.495), (.017, -.120),
        (.015, .291), (.013, .525)], 16, (0, tilt, 0))
    for h, s, r in ((-1.212, 1, .0175), (.533, -1, .0155)):
        sections = [(h+s*d, r*k, r*k, 0) for d, k in
                    ((0, .76), (.004, 1), (.022, 1), (.026, .94), (.047, .94))]
        _oval(m, 'Staff shoe', PATINA, p, sorted(sections), 14)
        for d in (.018, .040):
            m.tube('Shoe collar', EDGE, [p(0, 0, h+s*d), p(0, 0, h+s*d+.004)], r+.001, 14)
    for h in (-.310, -.020):
        _back_loop(m, p, h, tilt, .020, .020, .045)
    for base, length, turns, r in ((-.707, .219, 10, .020), (.060, .170, 8, .018)):
        m.tube('Grip cloth', 'hemp:79634A', [p(0, 0, base), p(0, 0, base+length)], r, 16)
        m.tube('Overlapping hem', TWINE,
               [p(r*cos(j*tau/9), r*sin(j*tau/9), base+length*j/(turns*9))
                for j in range(turns*9+1)], .0018, 5)
        for h in (base, base+length):
            m.tube('Grip stop', 'trim', [p(0, 0, h-.007), p(0, 0, h+.007)], r+.002, 14)
            m.tube('Waxed thread', TWINE, [p(0, 0, h-.002), p(0, 0, h+.002)], r+.003, 14)

    m.anchor('belt_r')
    _tab(m, mat='cloth:514336')
    linen = 'hemp:C7B38C'
    for s in (-1, 1):
        x, h = s*.028, -.114+.008*s
        _drape(m, linen, x, -.021, h+.020, .045, .130+.028*s, 'trim')
        m.lathe('Practice binding', linen, (x, -.041, h),
                [(.027, -.019), (.029, -.015), (.029, .015),
                 (.027, .019), (.008, .019), (.008, .013)], 18, FACE)
        m.tube('Rolled selvedge', 'hemp:9C835E',
               [(x+(.009+.00047*j)*cos(j*pi/6), -.060, h+(.009+.00047*j)*sin(j*pi/6))
                for j in range(40)], .00135, 5)
        m.tube('Binding tie', KNOT,
               [(0, -.015, -.064), (x, -.033, h+.019),
                (x, -.049, h), (0, -.063, -.115)], .003, 6)
    m.tube('Bundle cord', KNOT, [(-.046, -.060, -.118), (0, -.063, -.115),
           (.050, -.061, -.108), (.054, -.032, -.106), (.048, -.016, -.107),
           (-.048, -.016, -.117), (-.054, -.031, -.118)], .0034, 6, True)
    m.ellipsoid('Binding knot', KNOT, (0, -.062, -.115), (.009, .007, .010), 10, 5)


def build(m, i):
    """Emit the equipment on the designated garment pivots only."""
    if i == 9:
        _scales(m)
    elif i == 10:
        _scribe(m)
    elif i == 11:
        _weapon(m, saber=True)
    elif i == 12:
        _broker(m)
    elif i == 13:
        _host(m)
    elif i == 14:
        _lantern(m)
    elif i == 15:
        _instructor(m)
    elif i == 16:
        _weapon(m, saber=False)
