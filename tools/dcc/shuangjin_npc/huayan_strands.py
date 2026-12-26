"""Fine rose silk over Hua Yan's original swept locks and double crown.

The guides are in millimetres on the unposed BodyClean mesh. Roots are
seated against the actual hair surface, including the textured fringe on
the forehead island. Leave the flower pins and pearl chains unobstructed.
"""
import numpy as np

from geometry import spline


def _curve(pts, steps, length):
    """Use more tube sections on turns and fewer on the straight falls."""
    pts[1:-1] += .113*np.diff(pts, n=2, axis=0)
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    knots = np.column_stack((arc, pts))
    samples = np.linspace(0., 1., steps*6+1)
    path = np.array([spline(knots, d) for d in samples*length*arc[-1]])
    tangents = np.diff(path, axis=0)
    tangents /= np.linalg.norm(tangents, axis=1, keepdims=True)
    bend = np.linalg.norm(np.diff(tangents, axis=0), axis=1)
    density = 1.+np.sqrt(bend*100.)
    weight = np.r_[0., np.cumsum(np.r_[density, density[-1]])]
    t = np.interp(np.linspace(0., weight[-1], steps+1), weight, samples)
    return t, np.array([spline(knots, d) for d in t*length*arc[-1]])*.001


def _surface(faces, axis, sign):
    """Return the outer skin of the opaque mesh along a principal axis."""
    a, b, c = faces.transpose(1, 0, 2)
    j, k = (axis+1) % 3, (axis+2) % 3
    x, y = b[:, j]-a[:, j], b[:, k]-a[:, k]
    u, v = c[:, j]-a[:, j], c[:, k]-a[:, k]
    det = x*v-y*u
    inv = np.divide(1., det, out=np.zeros_like(det), where=abs(det)>1.e-8)

    def seat(point, root=True):
        dx, dy = point[j]-a[:, j], point[k]-a[:, k]
        s, t = (dx*v-dy*u)*inv, (dy*x-dx*y)*inv
        keep = (s>=0.) & (t>=0.) & (s+t<=1.) & (inv!=0.)
        depth = a[keep, axis]*(1.-s[keep]-t[keep])
        depth += b[keep, axis]*s[keep] + c[keep, axis]*t[keep]
        if not len(depth) or (root and abs(sign*np.max(sign*depth)-point[axis])>11.):
            raise ValueError('Unexpected surface under a Hua Yan hair root')
        if not root:
            return np.max(sign*depth)
        point[axis] = sign*(np.max(sign*depth)-.84)
    return seat


def add(model, v, tri, mat):
    """Append tapered head-bound strands to the existing lash mesh."""
    model.anchor('head')
    head = (mat<=2) & (v[tri, 2].max(1)>1.39)
    faces = np.asarray(v[tri[head]], dtype=float)*1000.
    front = _surface(faces, 1, -1)
    crown = _surface(faces, 2, 1)
    rng = np.random.default_rng(170317)
    rose = ('A66766', 'C3837D', 'DAA099', 'F3C6B4', 'BB7773')

    def fan(name, seat, count, steps, spread, *guide):
        # A shared sweep breaks up progressively towards the ends. Vary
        # length and normal lift independently of the fan's parting angle.
        guide = np.array(guide, dtype=float)
        guide[:, 0] *= side
        g = np.linspace(0., 1., len(guide))[:, None]
        for j in range(count):
            offset = (j+rng.uniform(.1, .9))*2./count-1.
            flow = offset*np.asarray(spread)
            flow[0] *= side
            pts = guide + flow*(.57+.54*g)
            pts += rng.uniform(-.39, .39, pts.shape)
            # Let neighbours peel away at different points of the turn.
            drift = np.linalg.norm(spread)*.53
            bend = np.sin(np.pi*g)
            pts += bend*rng.uniform(-drift, drift, 3)
            pts += bend*(g-.5)*4.*rng.uniform(-drift, drift, 3)
            seat(pts[0])
            t, path = _curve(pts, steps*8//5, rng.uniform(.68, 1.))
            width = rng.uniform(.000105, .000171)
            radii = width*(1.-.86*t**2.1)
            dye = rose[rng.integers(len(rose))]
            strand = model.tube(name, 'silk:'+dye, path, radii, sides=3)
            # Silk vertex dye fades from the shadowed roots to sunlit tips.
            strand.tint = [(k, k, k) for k in .68+.51*np.sqrt(t) for _ in range(3)]

    for side in (-1, 1):
        temple = _surface(faces, 0, side)
        left = side<0
        # The left wave is fuller and rolls further forward at its crest.
        d = 5 if left else 0
        fan('Parting', front, 5, 10, (1., -.6, 2.7),
            (5,-109,1564), (13,-117,1567), (23,-121-d,1567),
            (32,-125-d,1562), (39,-123-d,1552), (42,-118-d,1541))
        fan('Downy fringe', front, 4, 8, (.6, -1., 1.6),
            (9,-112,1561), (16,-116,1561), (24,-117,1559),
            (31,-117,1555), (35,-116,1549))
        fan('Raised wave', front, 4, 12, (2., .7, 3.8),
            (10,-112,1572), (22,-120,1579), (36,-119,1577),
            (50,-114,1565), (59,-107,1550), (66,-103,1531))
        fan('Temple roll', front, 5, 12, (3., -1., .6),
            (35,-123,1561), (45,-124-d,1549), (50,-121-d,1531),
            (56,-111,1511), (60,-102,1497), (64,-90,1484))
        fan('Loose temple curl', front, 3, 14, (2., 1.4, 1.),
            (52,-114,1542), (59,-115,1522), (62,-105,1498),
            (62,-94,1478), (57,-91,1461 if left else 1468),
            (56,-89,1445) if left else (53,-90,1456))
        fan('Temple veil', front, 4, 11, (2.8, -1.7, 1.),
            (58,-111,1534), (69,-105,1518), (75,-88,1497),
            (76,-71,1477), (73,-61,1463))
        # Sweep into the comb above the hanging pearls.
        fan('Silk sweep', temple, 4, 12, (1., 2., 4.),
            (80,-57,1550), (86,-44,1554), (92,-23,1556),
            (94,2,1561), (90,26,1571), (86,42,1588))
        fan('Ear sweep', temple, 3, 11, (-1., 2., 3.),
            (89,-46,1491), (94,-30,1487), (95,-5,1486),
            (93,20,1497), (92,41,1515))
        # Follow the two different crowns over the top of the head.
        fan('Crown arc', crown, 5, 15, (4., 2., 2.7),
            (13,-8,1669 if left else 1660), (18,9,1679 if left else 1676),
            (26,29,1681 if left else 1679), (32,50,1671 if left else 1674),
            (31,68,1654), (24,82,1635))
        fan('Chignon', crown, 4, 12, (5., -.5, 2.),
            (44,10,1662), (54,23,1667), (64,41,1659),
            (70,56,1642), (72,69,1620), (66,78,1598))
        fan('Side coil', temple, 3, 11, (1., 4., 3.),
            (82,30,1611), (87,45,1599), (88,64,1587),
            (82,83,1582), (68,97,1585), (57,101,1593))
        # The two long wisps frame the original translucent strips. End
        # well clear of the shoulder so all strands can follow the head.
        fan('Long veil', temple, 5, 13, (3.8, 4.5, 2.),
            (86,-10,1482), (86,-24,1461), (85,-35,1438),
            (82,-32,1412), (85,-25,1387), (95,-18,1364))
        fan('Trailing silk', temple, 4, 13, (3., 5., 2.),
            (90,15,1472), (94,5,1450), (99,-3,1429),
            (103,-4,1408), (100,-2,1391), (95,3,1378))
        if not left:
            # The narrower wave has an extra short curl just above the brow.
            fan('Temple fringe', front, 4, 9, (2.1, .8, .4),
                (34,-122,1558), (41,-122,1547), (43,-117,1535),
                (42,-114,1523), (43,-114,1512), (47,-113,1505))
        _locks(model, side, temple, front)


def _locks(model, side, temple, front):
    """Lay convex, closed ribbons across the side rolls and parted wave."""
    rng = np.random.default_rng(8117+side)
    colours = ('BC7B73', 'CC8981', 'A86B66', 'BC8078', 'D4978D')
    # More samples on the exposed half for the fine ridge and inner shadow.
    angle = np.pi*np.array([0., .15, .29, .44, .58, .77, 1., 1.32, 1.68])
    cross = np.cos(angle)
    arch = np.sin(angle)
    sheen = np.array([.61, .82, 1.41, 1.08, 1.29, .84, .64, .48, .48])
    t = np.linspace(0., 1., 41)

    def lock(name, seat, controls, width, loft, colour):
        # Local chart runs from the hairline towards the bun, or outwards
        # from the central part. A swept cross-section follows each bend.
        controls = np.array(controls, dtype=float)
        arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(controls, axis=0), axis=1))]
        knots = np.column_stack((arc, controls))
        u, z = np.array([spline(knots, d) for d in t*arc[-1]]).T
        du, dz = np.gradient(u), np.gradient(z)
        span = np.hypot(du, dz)
        if seat is front:
            path = np.column_stack((u*side, np.zeros_like(t), z))
            across = np.column_stack((-dz*side, np.zeros_like(t), du))
            normal = np.array([0., -1., 0.])
        else:
            path = np.column_stack((np.zeros_like(t), u, z))
            across = np.column_stack((np.zeros_like(t), -dz, du))
            normal = np.array([side, 0., 0.])
        taper = np.maximum(0., np.sin(np.pi*t))**(.65 if seat is temple else .82)
        half = width*(.04+.96*taper)*(1.+rng.uniform(-.28,.28)*np.sin(2.*np.pi*t))
        across *= (half/span)[:, None]
        levels = np.array([[seat(p+a*f, False) for f in (-.8, 0., .8)]
                           for p, a in zip(path, across)])
        # Bridge pits without replicating their corners in the silk.
        depth = levels[:, 1].copy()
        tilt = np.clip((levels[:, 2]-levels[:, 0])*.625, -half, half)
        for _ in range(12):
            depth[1:-1] += np.clip(.29*np.diff(depth, n=2), -.49, 2.2)
            tilt[1:-1] += .25*np.diff(tilt, n=2)
        if seat is temple:
            loft *= .63
            # A smooth envelope carries each fan past the bead chains.
            # Blend back below the source volume at the part and tie.
            outline = np.interp(u,[-90.,-78.,-63.,-45.,-35.,-21.,3.,25.,42.,60.],
                                [75.,80.,85.,86.,86.,91.,94.,91.,86.,76.])
            if side<0:
                outline += 2.
            blend = np.minimum(1., taper*1.35)
            outline -= (np.abs(z-1517.)/31.)**2 * 2.1
            depth += (outline-depth)*blend + .56*taper - 2.8*(1.-taper)**1.65
            depth -= 1.9*np.clip((-u-48.)/21.,0.,1.)**1.3
        else:
            depth += .85*taper - 1.46*(1.-taper)**2
        relief = depth[:, None]+tilt[:, None]*cross+loft*(.09+.91*taper[:, None])*arch
        if seat is temple:
            # Where the source rolls stand proud of the ribbon, raise whole
            # sections clear of them so that no ragged edge cuts through.
            top = depth[:, None]+tilt[:, None]*cross[1:6]+loft*(.09+.91*taper[:, None])*arch[1:6]
            under = np.array([[seat(p+a*f, False) for f in cross[1:6]]
                              for p, a in zip(path, across)])
            lift = np.clip((under+.30-top).max(1), 0., 3.2)*np.minimum(1., taper*2.2)
            lift = np.array([lift[max(0, k-2):k+3].max() for k in range(len(lift))])
            for _ in range(8):
                lift[1:-1] += .25*np.diff(lift, n=2)
            depth += lift
        rows = path[:, None]+across[:, None]*cross[:, None]+relief[:, :, None]*normal
        if seat is temple:
            # Slide under the two strings of pearls in the source mesh.
            limit = np.interp(rows[:, :, 1], [-61.,-53.,-46.,-35.,-27.,-19.],
                              [94.,90.,88.,88.,94.,101.])
            if side < 0:
                limit += 2.35
            # Shift whole sections so both the rounded ridge and the
            # thickness at the hidden cap survive under the beads.
            tuck = np.maximum(0., side*rows[:, :, 0]-limit).max(axis=1)
            rows[:, :, 0] -= side*tuck[:, None]
        part = model.grid(name, 'silk:'+colours[colour % len(colours)], rows*.001,
                          closed=True, caps=True, reverse=side<0)
        # Stretch the silk weave along the lock so it reads as fine strands.
        part.uvs = [(a, b*.07) for a, b in part.uvs]
        tone = (.49+.55*taper[:, None])*sheen
        if seat is temple:
            shade = .77 + .15*np.cos(2*np.pi*(colour-.3)/4.6)
            tone = (.58+.22*taper[:,None])*shade*(.42+.54*sheen)
        part.tint = [(f, f, f) for f in tone.ravel()]
        if name == 'Gathered wave':
            # Follow the lit surface with finer strays that wander between
            # ridges and disappear under the tips. Vary phase per group.
            for j in range(3):
                phase = colour*3.79+j*.77
                sweep = (.17+.19*j + .14*np.sin(5.*t+phase))*np.pi
                sheen_path = path + across*np.cos(sweep)[:,None]
                silk = depth + np.cos(sweep)*tilt + (loft+.48+.28*np.cos(7.*t+phase))*np.sin(sweep)*taper
                sheen_path += (silk-tuck)[:,None]*normal
                width0 = (.000077+.000077*(j%3))*(.1+.9*taper)
                model.tube('Comb glint','silk:'+('905756','DA9389','BE7874')[j],
                           sheen_path*.001,width0,sides=3)

    for j in range(13):
        s = (j+.37*np.sin(j*1.72))/12.
        rise = rng.uniform(-2.7, 2.7)
        start = rng.uniform(-94., -79.)
        lock('Gathered wave', temple,
             [(start, 1542+17*s+rise), (-70., 1529+24*s+rise), (-52.,1511+38*s+rise),
              (-32.,1499+46*s+rise*.72),(-8., 1489+54*s+rise*.5),
              (13., 1492+54*s-rise*.27+2.3*np.sin(j*1.1)),
              (32., 1498+52*s-rise*.62+2.4*np.cos(j*.9)),
              (48.-5*s, 1516+43*s-rise), (58.-10*s, 1537+30*s+rise)],
             rng.uniform(4.1, 6.5), rng.uniform(.63, 1.25), j+1)
    for j in range(5):
        s = j/4.
        rise = rng.uniform(-1.35,1.35)
        lock('Parted satin', front,
             [(2.+s, 1559+10*s), (15., 1566+13*s+rise),
              (29., 1565+14*s+rise), (41.+4*s, 1554+14*s),
              (50.+7*s+rise, 1535+15*s), (55.+10*s, 1507+13*s+5*rise)],
             rng.uniform(1.7,3.1), rng.uniform(.53,.84), 2-j)
