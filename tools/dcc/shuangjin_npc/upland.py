"""Walking loads from the terraces and headland of Shuangjin (17–24).

Metres in the named garment frame. The pack straps across the chest belong
to the costume. Lashings and fittings on the loads belong to the trades.
"""

from math import cos, pi, sin, sqrt, tau


_BRASS = 'brass:A27B45'
_EDGE = 'brass:C19B5E'
_BRONZE = 'brass:736540'
_IRON = 'iron:494948'
_HIDE = 'leather:56382A'
_CORD = 'cord:735238'
_TWINE = 'cord:B89864'
_ASH = 'wood:A67446'
_ELM = 'wood:67412D'
_INK = 'lacquer:27282B'
_RED = 'cord:863933'
_FACING = (pi/2, 0, 0)


def _add(a, b, t=1):
    return tuple(x + y*t for x, y in zip(a, b))


def _unit(v):
    length = sqrt(sum(x*x for x in v))
    return tuple(x/length for x in v)


def _cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w-z*v, z*u-x*w, x*v-y*u


def _sections(m, name, mat, rows, *, loop=False, smooth=True):
    """Loft CCW rings along their normal. Use a return wall for open vessels."""
    n = len(rows[0])
    verts = [p for row in rows for p in row]
    faces = []
    for j in range(len(rows) if loop else len(rows)-1):
        a, b = j*n, (j+1) % len(rows)*n
        for k in range(n):
            l = (k+1) % n
            faces.append((a+k, a+l, b+l, b+k))
    if not loop:
        for j, sign in ((0, -1), (len(rows)-1, 1)):
            center = len(verts)
            verts.append(tuple(sum(axis)/n for axis in zip(*rows[j])))
            faces.extend((center, n*j+k, n*j+(k+sign) % n) for k in range(n))
    m.mesh(name, mat, verts, faces, smooth=smooth)


def _tab(m, x=0, mat=_HIDE):
    """Folded keeper with a riveted return and exposed hanging ring."""
    m.box('Belt keeper', mat, (x, -.005, -.002), (.028, .013, .099), .004)
    m.box('Turned tab', mat, (x, -.014, -.031), (.025, .01, .041), .004)
    m.ring('Sling ring', _BRASS, (x, -.013, -.052), .014, .0028, 14, 6, _FACING)
    m.ellipsoid('Peened stud', _EDGE, (x, -.019, -.024), (.0048, .002, .0048), 8, 4)


def _blade(m, name, mat, foot, tip, width, bow, roll=0):
    """A folded, tapering blade of foliage with a curved midrib."""
    along = _unit(_add(tip, foot, -1))
    side = _unit(_cross((0, 1, 0), along))
    face = _cross(along, side)
    side = _add(tuple(x*cos(roll) for x in side), face, sin(roll))
    face = _cross(along, side)
    # Bend only across the blade. A vertical displacement parallel to the
    # midrib would fold the sections back through each other at steep angles.
    arc = _add((0, 0, bow), along, -along[2]*bow)
    rows = []
    for t, w in ((0, .09), (.3, .83), (.62, 1), (.89, .41), (1, .044)):
        base = _add(_add(foot, _add(tip, foot, -1), t), arc, 4*t*(1-t))
        rows.append([_add(_add(base, side, width*w*x), face, width*w*y)
                     for x, y in ((1, 0), (0, .29), (-1, 0), (0, .10))])
    _sections(m, name, mat, rows, smooth=False)


def _hamper(m, *, high):
    """Alternating split cane passes in front of and behind twelve stakes."""
    bottom, top, rx, ry = (-.316, .045, .132, .084) if high else (-.266, -.031, .182, .086)
    cy = .099
    count = 10 if high else 9
    pitch = (top-bottom)/count

    def point(k, z, extra=0):
        a = k*tau/24
        taper = .68 + .32*(z-bottom)/(top-bottom)
        return (rx*taper+extra)*cos(a), cy+(ry*taper+extra)*sin(a), z

    def rim(h, r=0):
        return [point(k, h, r) for k in range(24)]

    for x in (-.062, .062):
        m.box('Padded pack rail', _HIDE, (x, .021, (bottom+top)/2),
              (.034, .043, top-bottom-.014), .007)
    _sections(m, 'Basket sole', _ELM, [rim(bottom-.009), rim(bottom+.01)])
    bed = top - (.061 if high else .016)
    _sections(m, 'Linen liner', 'hemp:726042', [rim(bottom, -.007), rim(top-.003, -.008),
                                                rim(top-.004, -.012), rim(bed, -.014)])
    for k in range(0, 24, 2):
        m.tube('Rattan stake', 'bamboo:84603C', [point(k, bottom), point(k, top)], .005, 6)
    for row in range(count):
        z = bottom + row*pitch
        straw = ('straw:C39961', 'straw:B68A51', 'straw:B8905C')[row % 3]
        if row in (1, count-2):
            straw = 'straw:795138' if high else 'straw:89603D'
        bands = []
        for dz, offset in ((.0006, .002), (pitch-.0006, .002),
                           (pitch-.0006, -.002), (.0006, -.002)):
            bands.append([point(k, z+dz, offset+.005*cos(k*pi/2+row*pi)) for k in range(24)])
        _sections(m, 'Basket weave', straw, bands, loop=True)
    for z, r in ((top, .009), (bottom, .007)):
        m.tube('Bent cane rim', 'bamboo:7C502E', rim(z), r, 6, closed=True)
    for k in (0, 3, 6, 9, 12, 18):
        for offset in (-.12, .12):
            m.tube('Lip binding', _TWINE,
                   [point(k+offset, top+.01*sin(j*pi/3), .01*cos(j*pi/3)) for j in range(6)],
                   .0022, 4, closed=True)
    return cy, top


def _orchard(m):
    m.anchor('back')
    y, z = _hamper(m, high=False)
    # A shallow load of late persimmons, with a four-lobed calyx pulled
    # down over each shoulder. Only two fruit sit on the second layer.
    for j, (x, dy, dz, r) in enumerate((
            (-.125, -.008, .002, .038), (-.058, -.036, .009, .042),
            (.022, -.04, .014, .041), (.104, -.023, .003, .045),
            (-.079, .041, .006, .040), (.004, .041, .004, .045),
            (.085, .041, .011, .038), (-.026, .004, .055, .039),
            (.056, .006, .061, .042))):
        c = (x, y+dy, z+dz)
        color = ('food:B5542B', 'food:D07B37', 'food:BB6227', 'food:AB4224')[j % 4]
        rows = []
        for h, s in ((-.79, .34), (-.59, .80), (-.15, 1), (.37, .96), (.72, .62), (.69, .18)):
            rows.append([_add(c, (cos(a)*s*(1+.045*cos(4*a+j)), sin(a)*s*(1+.045*cos(4*a+j)), h), r)
                         for a in (k*tau/12 for k in range(12))])
        _sections(m, 'Ripe persimmon', color, rows)
        apex = _add(c, (0, 0, .742*r))
        _sections(m, 'Calyx', 'leaf:626035',
                  [[_add(apex, (cos(a)*s, sin(a)*s, h), r)
                    for k, a in enumerate(j+t*pi/4 for t in range(8))
                    for s in [(.61 if k % 2 else .24)*scale]]
                   for h, scale in ((-.04, 1), (.055, .59))])
        m.tube('Cut spur', _ELM, [apex, _add(apex, (.006*cos(j), .005*sin(j), .013))],
               [.0038, .002], 5)
    for j, (base, end) in enumerate((
            ((-.092, .15, -.035), (-.172, .192, -.047)),
            ((-.122, .102, -.024), (-.196, .108, .041)),
            ((-.085, .092, -.019), (-.12, .133, .095)),
            ((.064, .155, -.028), (.163, .192, .018)),
            ((.091, .118, -.029), (.146, .077, .071)),
            ((.022, .165, -.028), (-.057, .198, -.082)))):
        _blade(m, 'Harvest leaf', ('leaf:536039', 'leaf:74723A')[j % 2],
               base, end, .022, .037, j*.64)


def _flower(m, c, axis, r, shade, inner, phase):
    """Ruffled outer petals and a tighter, offset inner whorl."""
    axis = _unit(axis)
    u = _unit(_cross((0, 0, 1), axis))
    v = _cross(axis, u)
    for layer, mat in enumerate((shade, inner)):
        rows = []
        count = 15 if layer else 18
        for s, h in ((.11, -.46), (.7, -.21), (1, .27), (.91, .32), (.63, -.045), (.19, -.15)):
            row = []
            for k in range(count):
                a = k*tau/count + phase + layer*.44 + h*.3
                w = (1-.23*(k % 3 == 0)*s)*s*(1-.41*layer)
                height = h+.29*layer + s*(.084*sin(4*a)-.16*(k % 3 == 0))
                row.append(_add(_add(_add(c, u, r*w*cos(a)), v, r*w*sin(a)), axis, r*height))
            rows.append(row)
        _sections(m, 'Offering blossom', mat, rows)
    m.ellipsoid('Pollen', 'leaf:C69039', _add(c, axis, .29*r), (r*.235,)*3, 8, 4)


def _florist(m):
    m.anchor('back')
    y, z = _hamper(m, high=True)
    # Flowers open away from the head. Keep stems gathered below the lip.
    for j, (x, dy, h, r) in enumerate(((-.126, .03, .108, .041), (-.062, .038, .172, .046),
                                     (.015, -.009, .122, .049), (.117, .028, .138, .04),
                                     (.068, .053, .055, .049), (-.044, .054, .058, .052))):
        c = (x, y+dy, z+h)
        foot = (x*.25, y, z-.067)
        bend = (x*.71, y+dy*.69, z+h*.39)
        m.tube('Peony stalk', 'leaf:58623D', [foot, bend, c], [.004, .003, .0026], 5)
        colors = [('leaf:A04345', 'leaf:D58175'), ('leaf:DDB58D', 'leaf:F1DAB0'),
                  ('leaf:CE7867', 'leaf:EAA491')][j % 3]
        _flower(m, c, (x*6, .44+dy*8, .35+h*3), r, *colors, j)
    for j, (x, dy, h) in enumerate(((-.18, .045, .056), (.171, .06, .008),
                                    (-.12, -.03, .184), (.106, -.027, .21),
                                    (.034, .016, .239), (.125, .083, -.034),
                                    (-.105, .088, -.06), (-.15, .072, .01),
                                    (.17, .029, .105), (.003, .099, -.013))):
        _blade(m, 'Bouquet greens', ('leaf:3E5938', 'leaf:67743F', 'leaf:4E683D')[j % 3],
               (x*.33, y+dy*.42, z-.066), (x, y+dy, z+h), .017+j%3*.004, .056, j*.85)


def _bobbin(m, x, y, z, r, length, mat):
    half = length/2
    c = (x, y, z)
    m.lathe('Bobbin', _ASH, c, [(r*.84, -half), (r, .004-half), (r, .008-half),
                                (r*.48, .011-half), (r*.48, half-.011), (r, half-.008),
                                (r, half-.004), (r*.84, half)], 12)
    m.lathe('Spun yarn', mat, c, [(r*.61, .009-half), (r*.89, .014-half),
                                   (r*.89, half-.016), (r*.61, half-.009)], 12)
    for j in (-1, 0, 1):
        m.ring('Cross winding', mat, (x, y, z+j*length*.145),
               r*.89, .001, 12, 4, (.22, .27*j, 0))


def _loom(m):
    m.anchor('belt_l')
    _tab(m)
    # The two rails form a hollow boat. A removable spindle seats in
    # the ends, with a selvage thread running out through the side eye.
    center = -.162
    y = -.033
    for side in (-1, 1):
        rows = []
        for z, outer, inner in ((-.126, .004, 0), (-.111, .015, 0), (-.074, .031, 0),
                                (-.061, .034, .015), (-.05, .035, .019), (.05, .035, .019),
                                (.061, .034, .015), (.074, .031, 0), (.111, .015, 0), (.126, .004, 0)):
            depth = .008 + .008*(outer/.035)
            rows.append([(side*(inner+(outer-inner)*w), y+side*depth*v, center+z)
                         for w, v in ((.21, -1), (.77, -.89), (1, -.35), (1, .35),
                                      (.77, .89), (.21, 1), (0, .68), (0, -.68))])
        _sections(m, 'Polished shuttle rail', 'wood:97552E', rows)
    m.tube('Spindle', _IRON, [(0, y, center-.082), (0, y, center+.082)], .003, 8)
    _bobbin(m, 0, y, center, .015, .117, 'silk:BC895A')
    m.ring('Thread eye', _EDGE, (.026, y-.015, center+.006), .005, .0019, 12, 5, _FACING)
    m.tube('Selvage', 'silk:E0B579', [(0, y-.012, center-.019), (.026, y-.016, center+.006),
                                      (.038, y-.007, center+.009), (.039, y-.002, center-.036)],
           .00095, 5)
    for z in (-.109, .109):
        m.lathe('Horn shoe', 'horn:483531', (0, y, center+z),
                [(.006, -.019), (.018, .001), (.02, .005)] if z < 0 else
                [(.02, -.005), (.018, -.001), (.006, .019)], 12)
    for z in (-.072, -.065):
        m.tube('Shuttle loop', 'sash', [(.03*cos(a), y+.017*sin(a), z)
                                        for a in (j*tau/16 for j in range(16))], .0035, 6, closed=True)
    m.tube('Shuttle tie', _CORD, [(0, -.014, -.064), (0, -.018, -.072), (0, -.031, -.079)], .004)
    m.anchor('belt_r')
    _tab(m)
    # Returned work from the court, folded over a bar with the darn outside.
    m.tube('Cloth bar', _ELM, [(-.075, -.027, -.07), (.075, -.027, -.07)], .007)
    for side in (-1, 1):
        m.tube('Bar sling', _TWINE, [(0, -.014, -.064), (side*.069, -.025, -.054),
                                     (side*.069, -.032, -.076), (side*.069, -.022, -.072)], .003, 6)
    for layer, mat in enumerate(('lining', 'cloth:364B56')):
        rows = []
        for t, depth in ((0, .005), (.07, .007), (.37, .009), (.72, .008), (.945, .01), (1, .004)):
            row = []
            for face in (-1, 1):
                for k in range(-6, 7):
                    x = -.010*face*k
                    z = -.063-(.154-layer*.022)*(1-t) + .004*cos(38*x+layer)*(1-t)
                    dy = .004*sin(131*x+t*2)+.002*cos(55*x+4*t)
                    row.append((x, -.018-.017*layer+dy+face*depth, z))
            rows.append(row)
        _sections(m, 'Folded jacket', mat, rows)
    m.box('Darned knee patch', 'hemp:917254', (.019, -.047, -.162), (.058, .008, .047), .003)
    for j in range(6):
        x = -.004+.009*j
        for z in (-.18, -.144):
            m.tube('Running stitch', 'cord:D5BE8B', [(x, -.051, z-.004), (x+.002, -.052, z+.004)],
                   .00094, 4)
    for j, mat in enumerate(('silk:9E4634', 'silk:CCC19E')):
        x = -.034+.047*j
        _bobbin(m, x, -.06, -.095, .02, .078, mat)
    for z in (-.104, -.086):
        m.tube('Thread bundle tie', _CORD, [(-.055, -.033, z), (-.055, -.072, z),
                                            (-.035, -.079, z), (.018, -.079, z),
                                            (.039, -.067, z), (.045, -.032, z)], .0028, 6)


def _mender(m):
    m.anchor('belt_l')
    _tab(m)
    center = (0, -.08, -.169)
    profile = [(.041, -.076), (.043, -.068), (.039, -.065), (.054, -.047),
               (.067, -.015), (.069, .014), (.063, .036), (.051, .05),
               (.033, .059), (.032, .068), (.037, .071), (.037, .078),
               (.033, .08), (.028, .078), (.027, .057), (.045, .046), (.054, .025)]
    m.lathe('Cracked celadon', 'ceramic:7C9887', center, profile, 28)
    m.lathe('Bare clay foot', 'ceramic:9B6D52', center, [(.042, -.078), (.044, -.072)], 24)
    m.ring('Iron oxide lip', 'ceramic:5D5543', _add(center, (0, 0, .077)), .035, .0025, 24)

    def skin(angle, h, lift=.001):
        for (r, z), (r1, z1) in zip(profile, profile[1:]):
            if z <= h <= z1:
                a = r + (r1-r)*(h-z)/(z1-z) + lift
                return _add(center, (a*sin(angle), -a*cos(angle), h))

    crack = [(.07, -.065), (-.07, -.047), (.067, -.031), (.018, -.015),
             (.14, .002), (.073, .014), (.18, .036), (.117, .05), (.29, .059), (.22, .068)]
    m.tube('Old fracture', 'ceramic:42362E', [skin(a, z, .00032) for a, z in crack], .001, 5)
    for j, (a, z) in enumerate(crack[1:8]):
        d = .175 if j % 2 else .149
        m.tube('Butterfly staple', _BRASS, [skin(a+t*d, z+.001*t, h) for t, h in
                                           ((-1, -.003), (-1, .001), (0, .002),
                                            (1, .001), (1, -.003))], .00165, 6)
    for side in (-1, 1):
        a = side*.85
        m.tube('Knotted jar sling', _CORD,
               [(0, -.014, -.065), (side*.032, -.071, -.095),
                skin(a, .059), skin(a, .05), skin(a, .036), skin(a, .014), skin(a, -.015),
                skin(a, -.047), skin(a, -.067), skin(a, -.076), (0, -.08, -.249)], .004, 7)
        m.tube('Sling return', _CORD, [(0, -.014, -.065), skin(side*2.2, .05), skin(side*2.2, .036),
                                       skin(side*2.2, .014), skin(side*2.2, -.015), skin(side*2.2, -.047),
                                       skin(side*2.2, -.076), (0, -.08, -.249)], .0035, 6)
    for z, r in ((.063, .034), (-.047, .056), (-.054, .051)):
        m.ring('Cradle knotwork', _TWINE, _add(center, (0, 0, z)), r, .0032, 24)

    m.anchor('belt_r')
    _tab(m)
    m.box('Leather tool roll', 'leather:754D35', (0, -.022, -.136), (.119, .034, .154), .011)
    for j, x in enumerate((-.038, 0, .038)):
        z = (-.038, -.006, -.028)[j]
        m.lathe('Tool handle', (_ELM, _ASH, _ELM)[j], (x, -.043, z),
                [(.01, -.12), (.009, -.075), (.012, -.039), (.008, -.018), (.009, 0)], 10)
        m.lathe('Handle collar', _BRASS, (x, -.043, z), [(.01, -.014), (.01, -.002)], 10)
        if j == 1:
            m.box('Riveting hammer', _IRON, (x, -.043, z+.004), (.082, .024, .022), .004)
            m.box('Polished face', 'iron:938B7E', (x+.039, -.043, z+.004), (.009, .026, .024), .003)
        else:
            m.lathe('Burnisher', _IRON, (x, -.043, z),
                    [(.006, -.005), (.005, .009), (.002 if j else .006, .024)], 10)
        m.box('Tool pocket', _HIDE, (x, -.044, -.159), (.039, .036, .105), .01)
        m.ellipsoid('Pocket stud', _BRASS, (x, -.062, -.119), (.004, .002, .004), 8, 4)
    m.box('Roll binding', 'sash', (0, -.048, -.173), (.122, .036, .022), .004)


def _carrier(m):
    m.anchor('back')
    # Elliptical staves keep the load against the back. Hoop radii follow
    # the cooper's belly curve so no bands float free of the wood.
    cy, cz = .101, -.114
    n = 20
    levels = ((-.19, .112), (-.18, .115), (-.14, .12), (-.065, .127),
              (.018, .129), (.101, .125), (.164, .117), (.189, .113))

    def stave(a, h, r):
        return r*cos(a), cy+.698*r*sin(a), cz+h

    def radius(h):
        for (z0, r0), (z1, r1) in zip(levels, levels[1:]):
            if z0 <= h <= z1:
                return r0+(r1-r0)*(h-z0)/(z1-z0)

    for x in (-.056, .056):
        m.box('Coopered load pad', _HIDE, (x, .016, cz), (.051, .033, .331), .007)
    for j in range(n):
        a, b = (j+.013)*tau/n, (j+.987)*tau/n
        wood = ('wood:96613D', 'wood:855634', 'wood:8F5D3A', 'wood:9E7145', 'wood:95623C')[j % 5]
        _sections(m, 'Oak stave', wood, [[stave(a, z, r), stave(b, z, r),
                                         stave(b, z, r-.014), stave(a, z, r-.014)]
                                        for z, r in levels], smooth=False)
    angles = [j*tau/n for j in range(n)]
    _sections(m, 'Pitch seams', 'wood:423026',
              [[stave(a, z, r-.009) for a in angles] for z, r in levels[1:-1]])
    for h, width in ((-.161, .02), (-.072, .014), (.09, .014), (.16, .02)):
        rows = [[stave(a, z, radius(z)+delta) for a in angles]
                for z, delta in ((h-width/2, .001), (h-width/2+.002, .005),
                                 (h+width/2-.002, .005), (h+width/2, .001),
                                 (h+width/2, -.003), (h-width/2, -.003))]
        _sections(m, 'Forged iron hoop', _IRON, rows, loop=True)
        for a in (pi*.5, pi*.6):
            m.ellipsoid('Hoop rivet', 'iron:877961', stave(a, h, radius(h)+.005), (.004,)*3, 8, 4)
    for z in (-.176, .176):
        _sections(m, 'Barrel head', _ASH, [[stave(a, h, .108) for a in angles] for h in (z-.006, z+.006)])
    for j in range(-2, 3):
        x = .037*j
        d = .069*sqrt(1-(x/.104)**2)
        m.tube('Lid plank seam', _ELM, [(x, cy-d, cz+.182), (x, cy+d, cz+.182)], .001, 5)
    c = (-.036, cy+.014, cz+.181)
    m.lathe('Bung seat', _BRONZE, c, [(.032, 0), (.03, .006), (.024, .008)], 16)
    m.lathe('Fitted plug', _ELM, c, [(.022, .006), (.024, .022), (.021, .026)], 16)
    m.box('Stopper key', _ASH, _add(c, (0, 0, .03)), (.072, .018, .012), .004, (0, 0, .27))
    m.tube('Plug tether', _TWINE, [(-.066, .108, cz+.211), (-.102, .131, cz+.209),
                                   (-.109, .143, cz+.19), (-.11, .15, cz+.165),
                                   (-.094, .155, cz+.151)], .0028, 6)

    # The scoop rides open side out, secured to two eyes on the hoops.
    bowl = (.151, .138, -.226)
    m.lathe('Gourd ladle', 'wood:B87F42', bowl,
            [(.014, -.032), (.034, -.022), (.05, -.006), (.056, .014),
             (.055, .032), (.051, .033), (.049, .015), (.043, -.002),
             (.031, -.015), (.013, -.024)], 20, (-pi/2, 0, 0))
    m.ring('Dark ladle lip', _ELM, _add(bowl, (0, .031, 0)), .053, .0028, 20, 5, _FACING)
    m.tube('Dipper handle', _ASH, [(.147, .135, -.18), (.14, .151, -.151),
                                   (.115, .158, .063), (.106, .153, .103), (.104, .154, .118)],
           [.015, .011, .009, .014, .009], 10)
    for x, h in ((.137, -.072), (.119, .09)):
        z = cz+h
        m.tube('Dipper keeper', _TWINE, [stave(.28, h, radius(h)), (x+.013, .142, z+.006),
                                        (x+.01, .164, z+.006), (x-.006, .169, z),
                                        stave(.75, h, radius(h))], .004, 7)


def _shrine(m):
    m.anchor('belt_l')
    _tab(m)
    c = (0, -.044, -.199)
    m.lathe('Incense case', 'lacquer:67332A', c, [(.022, -.044), (.029, -.04), (.03, -.032),
            (.03, .092), (.032, .096), (.032, .106), (.026, .106), (.025, .076)], 20)
    for h, r in ((-.034, .03), (.068, .03), (.101, .032)):
        m.lathe('Case ferrule', _BRASS, _add(c, (0, 0, h)),
                [(r, -.006), (r+.002, -.005), (r+.002, .005), (r, .006)], 16)
    for j in range(13):
        a = j*tau/9
        d = .018 if j < 9 else .008
        x, y = d*cos(a), c[1]+d*sin(a)
        h = -.016+.008*cos(4*j)+.004*sin(j)
        m.tube('Unlit incense', ('wood:80573D', 'wood:AD7446', 'wood:9C633E')[j % 3],
               [(x, y, -.122), (x*1.18, y, h)], .0036, 6)
        m.tube('Joss stem', 'lacquer:A34232', [(x*1.17, y, h-.013), (x*1.19, y, h+.014)], .002, 5)
    m.ring('Paper band', 'paper:C9AD80', (0, c[1], -.059), .022, .0034, 16, 5)
    for s in (-1, 1):
        m.tube('Case suspension', _RED, [(0, -.014, -.065), (s*.027, -.024, -.091),
                                        (s*.03, -.046, -.126), (s*.017, -.071, -.13),
                                        (0, -.076, -.134)], .0033, 6)
    m.tube('Lid cord', _RED, [(.02, -.063, -.128), (.051, -.064, -.122),
                              (.061, -.069, -.151), (.058, -.071, -.183)], .0025, 6)
    m.lathe('Hanging cap', 'lacquer:67332A', (.058, -.065, -.185),
            [(.033, -.018), (.033, .005), (.027, .01), (.01, .013), (.007, .019)], 16, (.19, -.22, 0))
    m.ring('Cap rim', _BRASS, (.062, -.062, -.2), .032, .0028, 16, 5, (.19, -.22, 0))

    m.anchor('belt_r')
    _tab(m, mat='sash')
    # Drop below the folded hands before the cord comes forward over the robe.
    c = (0, -.063, -.192)
    eye = _add(c, (0, 0, .064))
    m.tube('Bell braid', _RED, [(0, -.014, -.064), (0, -.030, -.084),
                                (0, -.049, -.104), _add(eye, (0, 0, .014))], .005)
    m.ring('Cast crown eye', _BRONZE, eye, .014, .005, 14, 7, _FACING)
    # Swept-up skirt and rolled rim. Deep inner wall keeps the clapper visible.
    def bell(r, h, wave):
        return [_add(c, (r*cos(a), r*sin(a), h+wave*cos(4*a))) for a in (k*tau/32 for k in range(32))]

    outer = [(.056, -.053, .007), (.059, -.046, .006), (.054, -.042, .005),
             (.045, -.02, .002), (.041, .021, 0), (.036, .039, 0),
             (.028, .046, 0), (.012, .049, 0)]
    _sections(m, 'Shrine bell', 'brass:897441',
              [bell(*level) for level in [(.011, .042, 0), (.028, .036, 0), (.035, .016, 0),
                                            (.039, -.022, .002), (.05, -.052, .007)] + outer])
    m.tube('Chased lip', _EDGE, bell(.057, -.05, .007), .0023, 6, closed=True)
    for h, r in ((.023, .041), (.029, .04), (-.018, .045)):
        m.ring('Bell ridge', _BRONZE, _add(c, (0, 0, h)), r, .0018, 20, 5)
    for j in range(12):
        a = j*tau/12
        m.ellipsoid('Cast boss', _EDGE, _add(c, (.043*cos(a), .043*sin(a), .003)), (.0048,)*3, 7, 4)
    m.tube('Clapper shank', _IRON, [_add(c, (0, 0, .045)), _add(c, (0, 0, -.061))], .003, 6)
    m.ellipsoid('Bell tongue', _BRONZE, _add(c, (0, 0, -.059)), (.012, .012, .017), 12, 7)


def _signal(m):
    m.anchor('back')
    # A shallow rack spreads the three ferrules. Flag cloth is furled
    # around the poles, with one folded triangular fly still visible.
    for z, width in ((-.231, .173), (-.031, .219)):
        m.box('Rack crosspiece', _ELM, (0, .026, z), (width, .052, .044), .009)
        for dx in (-1, 1):
            m.box('Rack ferrule', _BRONZE, (dx*(width/2-.011), .026, z),
                  (.015, .055, .045), .004)
    for j, (color, border, top) in enumerate((('cloth:A13C31', 'cloth:CD9D62', .319),
                                             ('cloth:D8BD8B', 'cloth:713334', .389),
                                             ('cloth:3B5958', 'cloth:CABD98', .267))):
        side = j-1
        slope = .175*side

        def pole(z, dx=0, dy=0):
            return side*.075 + z*slope + dx, .077+dy, z

        m.tube('Flagstaff', _ASH, [pole(-.333), pole(top+.051)], [.014, .009], 10)
        for h in (-.231, -.031):
            x, y, _ = pole(h)
            m.tube('Rack tie', _CORD, [(x-.025, .028, h), (x-.019, y, h),
                                       (x, y+.019, h), (x+.019, y, h), (x+.025, .028, h)], .006, 6)
        m.tube('Heel cap', _IRON, [pole(-.342), pole(-.339), pole(-.303)], [.011, .016, .015], 10)
        m.tube('Finial', _BRASS, [pole(top+.012), pole(top+.037), pole(top+.046),
                                  pole(top+.057), pole(top+.068)], [.014, .011, .018, .014, .004], 12)
        # Raised fold moves around the shaft between the two bindings.
        def fold(t, extra=0):
            row = []
            for k in range(14):
                a = k*tau/14+t*1.35
                r = .024+.006*sin(pi*t)+.002*sin(5*a+4*t)+extra
                if k in (0, 1):
                    r += .019*sin(pi*t)**2
                row.append(pole(.009+(top-.009)*t-.009*sin(a*3)*((1-t)**4), r*cos(a), r*sin(a)))
            return row

        _sections(m, 'Furled signal', color, [fold(t) for t in (0, .05, .18, .35, .57, .79, .91, .97, 1)])
        for t in (.09, .89):
            _sections(m, 'Signal border', border, [fold(t-.03, -.002), fold(t-.029, .0016),
                                                  fold(t+.029, .0016), fold(t+.03, -.002)], loop=True)
        m.tube('Fly piping', border, [fold(t, .001)[1] for t in (0, .05, .18, .35, .57, .79, .91, .97, 1)],
               .0023, 5)
        for t in (.17, .81):
            m.tube('Flag lashing', _TWINE, fold(t, .002), .0034, 5, closed=True)
    _horn(m)


def _horn(m):
    m.anchor('belt_r')
    _tab(m)
    # A curved horn with a turned-back lining, mouthpiece and brass bell shoe.
    def rim(t, r):
        a = 1.36*t-.54
        center = (.013-.155*cos(.54)+.155*cos(a), -.056, -.077-.155*(sin(a)+sin(.54)))
        return [_add(center, (-cos(a)*cos(b), sin(b), sin(a)*cos(b)), r)
                for b in (k*tau/18 for k in range(18))]

    shape = ((0, .009), (.16, .011), (.34, .014), (.55, .019), (.73, .025),
             (.85, .032), (.945, .041), (1, .048), (1, .042), (.94, .036),
             (.85, .027), (.73, .018), (.58, .013))
    _sections(m, 'Water buffalo horn', 'horn:60483A', [rim(t, r) for t, r in shape])
    for t, r, end, r1 in ((-.046, .011, .103, .012), (.311, .016, .363, .017),
                          (.734, .028, .799, .031), (.948, .045, 1.01, .05)):
        _sections(m, 'Horn mounts', _BRASS, [rim(t, r), rim(end, r1), rim(end, r1-.004),
                                            rim(t, r-.004)], loop=True)
    m.tube('Horn sling', _RED, [(0, -.013, -.065), (.023, -.041, -.094),
                               (.033, -.069, -.127), (.05, -.055, -.147),
                               (.041, -.038, -.148), (0, -.018, -.064)], .0036, 6)
    m.tube('Bell tether', _CORD, [(0, -.013, -.065), (-.014, -.032, -.153),
                                  (-.009, -.049, -.25), (.025, -.082, -.235)], .0031, 6)


def _watch(m):
    # One civic casting for both ranks. Resolve the sibling in either the
    # standalone DCC module directory or the package used by Python tests.
    if __package__:
        from .civic import yamen_plaque
    else:
        from civic import yamen_plaque
    yamen_plaque(m)
    m.anchor('back')

    # Pivot the whole weapon around its shoulder saddle. This clears the
    # brim without lengthening the shaft or tipping the hanging horsehair.
    tilt = .178
    pivot = .013
    ct, st = cos(tilt), sin(tilt)

    def shaft(z, x=0, y=0):
        dz = z - pivot
        dx = .28*dz + x
        return .058+.28*pivot+ct*dx+st*dz, .068-.06*z+y, pivot+ct*dz-st*dx

    for h in (-.24, pivot):
        x, y, z = shaft(h)
        m.box('Harness saddle', 'leather:322B27', (x, (y-.012)/2, z), (.106, y-.009, .063),
              .01, (0, .273+tilt, 0))
        m.tube('Keeper strap', _HIDE, [shaft(h, dx, dy) for dx, dy in
                                       ((-.039, -.032), (-.028, .009), (-.013, .022),
                                        (.013, .022), (.028, .009), (.039, -.032))], .011)
        for s in (-1, 1):
            m.ellipsoid('Saddle stud', _BRASS, shaft(h, .036*s, .012), (.006, .004, .006), 8, 5)
    m.tube('Waxed ash shaft', 'wood:563527', [shaft(-1.113), shaft(-.454), shaft(.193)],
           [.0145, .017, .016], 14)

    def collar(name, mat, levels):
        m.tube(name, mat, [shaft(h) for h, r in levels], [r for h, r in levels], 14)

    collar('Iron butt', _IRON, [(-1.154, .01), (-1.137, .017), (-1.107, .019), (-1.042, .016)])
    for a, b in ((-.793, -.588), (-.371, -.274), (.072, .136)):
        collar('Grip leather', 'leather:302827', [(a, .017), (a+.006, .019), (b-.006, .019), (b, .017)])
        turns = round((b-a)/.016)
        m.tube('Spiral winding', _HIDE, [shaft(a+(b-a)*k/(turns*8), .0188*cos(k*pi/4), .0188*sin(k*pi/4))
                                         for k in range(turns*8+1)], .0016, 5)
    for h in (-1.054, -.79, -.591, -.37, -.277, .075, .135):
        collar('Brass binding', _BRASS, [(h-.006, .017), (h-.004, .02), (h+.004, .02), (h+.006, .017)])
    collar('Reinforced socket', _IRON, [(.13, .018), (.15, .025), (.174, .022), (.198, .031)])
    collar('Round guard', _BRASS, [(.182, .021), (.19, .052), (.198, .052), (.202, .041)])
    # Long asymmetric glaive case with a swept toe and folded brass chape.
    # Each station gives height, spine, belly and the thickness at the rib.
    outline = ((.198, -.029, .032, .02), (.226, -.03, .039, .022),
               (.306, -.039, .048, .021), (.37, -.044, .053, .02),
               (.431, -.05, .045, .018), (.475, -.06, .028, .016),
               (.512, -.073, -.007, .013), (.531, -.078, -.05, .01),
               (.535, -.076, -.068, .006))

    def row(station, extra=0):
        z, l, r, depth = station
        return [shaft(z, l+(r-l)*t+extra*(t*2-1), v*(depth+extra))
                for t, v in ((0, -.46), (.15, -.86), (.36, -1), (.94, -.43), (1, -.13),
                             (1, .13), (.94, .43), (.36, 1), (.15, .86), (0, .46))]

    _sections(m, 'Lacquered glaive case', _INK, [row(p) for p in outline], smooth=False)
    for name, stations in (('Throat', outline[:2]), ('Chape', outline[-3:])):
        _sections(m, name, _BRONZE, [row(p, .002) for p in stations], smooth=False)
    for k in (7, 2):
        m.tube('Raised rib', 'lacquer:79352A', [row(p)[k] for p in outline[:-1]], .003, 6)
    for k in (0, 1, 6):
        m.tube('Scabbard welt', _EDGE, row(outline[k], .002), .0022, 5, closed=True)
    for j in (1, 2, 4, 6):
        m.ellipsoid('Scabbard pin', _EDGE, row(outline[j], .002)[8], (.0045, .003, .0045), 8, 4)
    # Short bound horsehair tuft on the socket, hanging under gravity.
    lock = shaft(.174, .042, .018)
    m.tube('Tuft knot', _RED, [shaft(.17), lock, _add(lock, (.003, .004, -.019))], .007, 7)
    m.lathe('Horsehair', 'silk:79322A', lock, [(.019, -.147), (.016, -.106),
            (.012, -.057), (.006, -.034), (.009, -.024), (.005, -.014)], 14)
    m.lathe('Tassel band', _EDGE, lock, [(.009, -.031), (.009, -.025)], 12)
    for k in range(7):
        a = k*tau/7
        m.tube('Tuft strands', 'silk:974331', [_add(lock, (r*cos(a), r*sin(a), h))
                                              for r, h in ((.007, -.031), (.017, -.11),
                                                           (.021, -.149+.008*sin(a*3)))],
               [.002, .003, .0015], 5)


_BUILDERS = {17: _orchard, 18: _loom, 19: _mender, 20: _carrier,
             21: _florist, 22: _shrine, 23: _signal, 24: _watch}


def build(m, i):
    """Add only the equipment assigned to a terrace or headland resident."""
    if i in _BUILDERS:
        _BUILDERS[i](m)
