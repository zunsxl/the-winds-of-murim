"""Persimmons trained along D5's southern stair. All dimensions in cm.

Each trunk has its own bends and scaffold branches. The shorter limbs back
onto the buildings, leaving the longer fruit-bearing arms over the terraces.
Use the garden paint convention, red for flex and blue for the free blades.
"""
from math import atan2, cos, pi, sin, tau
from random import Random

from mathutils import Vector

from build_shuangjin_doors_props import BUD, CAKE, TEA, WOOD, circle


def crop(x, y, width=64, height=64):
    """Panel coordinates on the 2048 Household sheet, measured from top left."""
    return 2, ((x-width/2)/2048, (y-height/2)/2048, (x+width/2)/2048, (y+height/2)/2048)


# Cut the green blades along the bunch of cooking greens and the ripe
# skins out of the unbroken amber patch above the woven edge.
DARK = crop(1281, 1636, 32, 23)
LEAF = crop(1447, 1568, 26, 25)
APPLE = crop(1305, 1756, 33, 28)
HONEY = crop(245, 1582, 45, 28)
GOLD = crop(93, 1577, 29, 32)
RIPE = crop(285, 1706, 10, 9)
RUSSET = crop(240, 1629, 14, 16)
OLIVE = (1, (.563, .289, .576, .301))
MOSS = crop(1058, 1574, 25, 22)
Z = Vector((0, 0, 1))


def direction(angle):
    return Vector((cos(angle), sin(angle), 0))


def blade(m, mat, root, tip, side, lift, flex=.64):
    """A folded leaf with a cupped rim, an arched vein and a shaded underside."""
    root, tip = Vector(root), Vector(tip)
    axis = tip-root
    # Local basis from petiole to point. The ridge joins all six edges
    # on each side so that even a low grazing shot sees a solid leaf.
    normal = axis.cross(side).normalized()
    rim = [(0, 0), (.29, -.78), (.65, -1), (1, 0), (.66, .92), (.32, .84)]
    points = [root+axis*t+side*s+normal*(lift*sin(pi*t)) for t, s in rim]
    middle = root+axis*.50+normal*(lift-.29*side.length)
    delta = normal*(.066*side.length)
    ids = m.points([*points, middle+delta, middle-delta])
    a, b, c, d = mat[1]
    uv = [(a+(c-a)*t, 1-(b+d)/2+s*(d-b)/2) for t, s in [*rim, (.50, 0), (.50, 0)]]
    # Leaves tucked into the panniers are fixed under the fruit. Only
    # growing blades have an anchored base and a free end for wind.
    if flex:
        for vertex, (t, _) in zip(ids, [*rim, (.5, 0), (.5, 0)]):
            m.weights[vertex] = t*flex
    for i in range(6):
        for order in ((6, (i-1) % 6, i), (7, i, (i-1) % 6)):
            m.face(mat, [ids[j] for j in order], [uv[j] for j in order])


def persimmon(m, top, radius, mat=RIPE, *, dried=False, crown=True):
    """Oblate four-lobed fruit from blossom end to stem dimple."""
    x, y, z = top
    r = radius
    n = 8 if dried else 10
    profile = [(-1.58, .33), (-1.23, .82), (-.66, 1), (-.15, .83), (.03, .46), (0, .18)]
    if dried:
        profile = [(-1.94, .29), (-1.5, .78), (-.77, .93), (-.25, .65), (0, .29)]
    first = len(m.faces)
    m.loft(mat, [[(x+r*w*u*(1+.038*cos(4*i*tau/n)), y+r*w*v*(1+.038*cos(4*i*tau/n)), z+r*h)
                  for i, (u, v) in enumerate(circle(n))] for h, w in profile])
    m.smooth.update(range(first+2, len(m.faces)))
    # Wrap the shoulder in one chart, running over the lobes and
    # following the convergence at the blossom. Per-face projection
    # would repeat the same fleck at every meridian.
    a, b, c, d = mat[1]
    for i in range(len(profile)-1):
        v = 1-d+(d-b)*i/(len(profile)-1)
        w = v+(d-b)/(len(profile)-1)
        for j in range(n):
            start = a+(c-a)*j/n
            stop = a+(c-a)*(j+1)/n
            m.uvs[first+2+i*n+j] = [(start, v), (stop, v), (stop, w), (start, w)]
    if crown:
        for j in range(4):
            a = pi*.5*j+x
            d = direction(a)
            s = direction(a+pi/2)
            base = Vector(top)
            pts = m.points((base, base+r*(.39*d-.234*s+.065*Z),
                            base+r*(.82*d+.015*Z), base+r*(.4*d+.23*s+.075*Z),
                            base+r*(.47*d+.165*Z)))
            for face in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (2, 1, 0), (0, 3, 2)):
                m.face(BUD if dried else DARK, [pts[i] for i in face])


# (x, y, z, radius). The branch records are (trunk joint, elbow, end).
# Keep the short, old limbs lower than the new upright water shoots.
TREES = (
    (
        [(0, 0, 0, 30), (-4, 1, 19, 23), (-14, 3, 65, 19), (-9, 7, 109, 18),
         (12, 6, 152, 17), (23, 3, 178, 14), (27, 19, 208, 11), (53, 33, 246, 6)],
        [(3, (-56, 25, 157), (-113, 109, 220)),
         (4, (81, -14, 181), (161, -36, 210)),
         (4, (-26, -49, 199), (-123, -100, 263)),
         (5, (62, -62, 236), (38, -134, 295)),
         (6, (-22, 59, 258), (-42, 103, 308)),
         (7, (99, 59, 255), (128, 100, 291)),
         (7, (36, 5, 298), (19, -20, 350))],
    ),
    (
        [(0, 0, 0, 24), (3, 0, 14, 20), (13, -4, 63, 16), (12, -5, 109, 15),
         (2, 9, 164, 13), (-17, 8, 205, 10), (-12, 0, 237, 9), (-34, -10, 285, 7),
         (-36, -8, 321, 5.5)],
        [(3, (58, 14, 156), (124, 76, 203)),
         (4, (-48, 40, 223), (-109, 82, 258)),
         (5, (-53, -40, 234), (-75, -124, 270)),
         (5, (46, -28, 255), (132, -72, 310)),
         (6, (10, 64, 270), (3, 129, 333)),
         (7, (29, -43, 338), (48, -71, 379)),
         (8, (-86, 29, 367), (-88, 35, 396))],
    ),
    (
        [(0, 0, 0, 22), (3, 5, 25, 16), (6, 20, 70, 14), (23, 24, 116, 13),
         (18, 37, 141, 12), (3, 53, 194, 10), (-23, 51, 241, 8), (-31, 39, 280, 5)],
        [(3, (44, -19, 168), (73, -99, 223)),
         (4, (-31, 72, 184), (-89, 121, 204)),
         (5, (36, 87, 218), (73, 153, 247)),
         (5, (45, 17, 267), (83, -42, 287)),
         (6, (-87, 29, 269), (-110, 0, 292)),
         (7, (-54, -29, 314), (-37, -74, 343)),
         (7, (9, 89, 315), (19, 95, 340))],
    ),
    (
        [(0, 0, 0, 19), (-1, -3, 16, 15), (-15, -8, 53, 12), (-28, 3, 92, 11),
         (-21, 8, 119, 10), (6, 16, 165, 7), (12, 27, 201, 6)],
        [(3, (17, -16, 124), (79, -67, 167)),
         (3, (-49, 36, 143), (-101, 68, 179)),
         (4, (-68, -36, 188), (-101, -49, 222)),
         (4, (-2, -67, 202), (3, -95, 230)),
         (5, (70, 30, 193), (108, 76, 242)),
         (6, (28, 7, 245), (19, -24, 278)),
         (6, (-25, 48, 237), (-33, 64, 262))],
    ),
)


def trunk(m, nodes, rng):
    """Continuous lengthwise bark with a fluted stool and buried lateral roots."""
    rows = []
    circumference = circle(18)
    for i, (x, y, z, r) in enumerate(nodes):
        verts = []
        for j, (u, v) in enumerate(circumference):
            radius = r*(1.08 if j % 3 else .85)*rng.uniform(.92, 1.07)
            a = .14*sin(i*.81)
            verts.append((x+radius*(u*cos(a)-v*sin(a)), y+radius*(u*sin(a)+v*cos(a)), z))
        rows.append(m.points(verts))
    m.face(WOOD, rows[0][::-1])
    m.face(WOOD, rows[-1])
    for i, (low, high) in enumerate(zip(rows, rows[1:])):
        for j in range(len(circumference)):
            u = j*.052
            a, b = nodes[i][2]*.005, nodes[i+1][2]*.005
            m.face(WOOD, [low[j-1], low[j], high[j], high[j-1]],
                   [(u, a), (u+.052, a), (u+.052, b), (u, b)])

    # Low skirt, then steps of collision along the actual leaning bole,
    # leaving air and passage between the outstretched boughs.
    for a, b in zip(nodes, nodes[1:]):
        x, y, z, r = a
        u, v, h, s = b
        m.block(((x+u)/2, (y+v)/2, (z+h)/2), (r+s+abs(u-x)*.64, r+s+abs(v-y)*.64, h-z))

    # Let the mulch thin out into the planting bed between the roots.
    # Keep it separate from the crown's random stream.
    soil = Random(6514+m.shape*89)
    contour = [(u, v, soil.uniform(.72, 1.06)) for u, v in circle(29)]
    m.loft(CAKE, [[(r*u*q, r*v*q, z) for u, v, q in contour]
                  for z, r in ((0, 59), (.56, 54), (2.3, 42), (5.2, 31), (5.8, 18))])
    for i in range(17):
        a = 2.4*i
        start = direction(a)*soil.uniform(25, 37)+Z*.36
        for j in range(4):
            d = direction(a+soil.uniform(-1, 1))
            tip = start+d*soil.uniform(9, 21)+Z*soil.uniform(5, 19)
            blade(m, soil.choice((MOSS, DARK, LEAF, OLIVE)), start, tip,
                  Z.cross(d)*soil.uniform(1, 3), soil.uniform(2, 4))
    for j in range(7):
        a = j*tau/7
        d, s = direction(a), direction(a+.5*pi)
        q = rng.uniform(-1, 1)
        m.line(WOOD, [d*12+Z*26, d*26+s*q*6+Z*12, d*41+s*q*7+Z*6.4,
                      d*54+s*q*3+Z*2.6, d*57+Z], (11, 9, 6.1, 2.2, .64), 7)


def scars(m, stem, shape):
    """Expose two cut limbs and stringers of old bark below the crown."""
    rng = Random(3761+shape*23)
    for j in range(2):
        angle = shape*1.43+j*2.4-1.32
        position = Vector(stem[j+2][:3])
        radius = stem[j+2][3]
        along = direction(angle)
        s = direction(angle+pi*.5)
        end = position+along*(radius+4+j)+Z*(6+4*j)
        rings = []
        for d, width in ((-12, 7.3), (-4, 6.4), (-1, 5.4), (0, 5.1)):
            rings.append([end+along*d+width*(s*u+(Z-along*.41)*v) for u, v in circle(11)])
        m.loft(WOOD, rings)
        # Pale pith and the dark core under the rolled lip.
        m.line(BUD, (end-along*4, end+along*.75-Z*.5), (4.6, 3.16), 10)
        m.line(TEA, (end-along*1.75, end+along*1.32), (2.2, 1.32), 7)
    for j in range(12):
        a = tau*j/12+shape
        material = MOSS if j % 5 == 2 else WOOD
        i = j % 3+1
        points = []
        for k in range(5):
            t = k*.46
            index = i+int(t)
            u, v = stem[index], stem[index+1]
            f = t % 1
            radius = (1-f)*u[3]+f*v[3]+rng.uniform(-.8, 1)
            p = Vector(u[:3]).lerp(Vector(v[:3]), f)
            points.append(p+direction(a+.17*sin(t+j))*(radius if 0 < k < 4 else radius*.73))
        m.line(material, points, (.73, 1.58, 2.63, 1.7, .86), 5)
    for j in range(27):
        a = tau*j/27+shape
        p = direction(a)*rng.uniform(23, 36)+Z*.36
        out = direction(a+rng.uniform(-1.2, 1.2))
        tip = p+out*rng.uniform(7, 21)+Z*rng.uniform(5, 16)
        blade(m, rng.choice((LEAF, DARK, OLIVE, MOSS)), p, tip, Z.cross(out)*3.6, 2.5)


def spur(m, rng, p, angle, rise, palette, load):
    """Little fruit spur. Alternate the green petioles about a sinuous midrib."""
    out, side = direction(angle), direction(angle+pi/2)
    q = p+out*rng.uniform(15, 23)+side*rng.uniform(-5, 5)+Z*(.58*rise+4)
    end = q+out*rng.uniform(13, 21)+side*rng.uniform(-4, 4)+Z*(.42*rise)
    m.line(WOOD, (p, q, end), (.77, .52, .23), 4)
    if load:
        base = q.lerp(end, rng.uniform(.14, .65))
        pos = base+out*1.2-Z*rng.uniform(6, 9.4)
        m.line(BUD, (base, pos-Z*.4), (.48, .36), 5)
        persimmon(m, pos, rng.uniform(4.8, 5.71), RIPE if rng.random() < .76 else RUSSET)
    count = rng.randrange(9, 12)
    for i in range(count):
        t = (i+rng.uniform(.4, .95))/count
        root = p.lerp(q, t*2) if t < .5 else q.lerp(end, 2*t-1)
        a = angle+(-1 if i % 2 else 1)*(1.75-.88*t)+rng.uniform(-.32, .32)
        if i == count-1:
            a = angle+rng.uniform(-.27, .27)
        length = rng.uniform(17, 24)
        tip = root+direction(a)*length+Z*(rng.uniform(-.65, .47)*length+rise*.21)
        lateral = direction(a+.5*pi)*rng.uniform(.265, .37)+Z*rng.uniform(-.19, .19)
        blade(m, rng.choice(palette), root, tip, lateral*length, length*rng.uniform(.08, .22),
              .51+t*.35)


def branch(m, rng, start, elbow, end, radius, index, shape):
    d = end-start
    lateral = Z.cross(d).normalized()
    angle = atan2(d.y, d.x)
    verts = [start, start.lerp(elbow, .5)+lateral*rng.uniform(-8, 8), elbow,
             elbow.lerp(end, .55)+lateral*rng.uniform(-7, 7)+Z*rng.uniform(-5, 6), end]
    m.line(WOOD, verts, (radius, .87*radius, .73*radius, .51*radius, 2.1), 8)
    # Most of the leaf colour is local to the spray, not a uniform scatter.
    for i in range(4):
        a = angle+(1 if i % 2 else -1)*(1.53-i*.24)+rng.uniform(-.4, .4)
        if i == 3:
            a = angle+rng.uniform(-.4, .4)
        root = verts[1+i]
        mid = root+direction(a)*rng.uniform(18, 29)+Z*rng.uniform(-3, 24)
        tip = mid+direction(a+rng.uniform(-.63, .63))*rng.uniform(16, 32)+Z*rng.uniform(-5, 28)
        m.line(WOOD, (root, mid, tip), (2.23, 1.66, .68), 5)
        phase = rng.random()
        if phase < (.27, .34, .21, .26)[shape]:
            palette = (GOLD, HONEY, OLIVE, APPLE, OLIVE, LEAF)
        elif phase < .52:
            palette = (LEAF, LEAF, DARK, DARK, OLIVE, MOSS)
        else:
            palette = (LEAF, APPLE, APPLE, DARK, LEAF, OLIVE)
        starts = [root.lerp(mid, .57), mid, mid.lerp(tip, .63), tip]
        if (index+i) % 2:
            starts.append(verts[i].lerp(verts[i+1], .71))
        for j, stem in enumerate(starts):
            arm = a + (1 if j % 2 else -1)*(1.54-j*.36) + rng.uniform(-.6, .6)
            if j == 4:
                arm = angle+(-1 if i % 2 else 1)*1.7
            heavy = j == (i+index+shape) % 4 or (j == 2 and i == 1)
            rise = rng.uniform(-24, 8) if heavy else rng.uniform(-4, 31)
            spur(m, rng, stem, arm, rise, palette, heavy)


def tree(m):
    shape = m.shape
    stem, arms = TREES[shape]
    rng = Random(818+93*shape)
    trunk(m, stem, rng)
    scars(m, stem, shape)
    for i, (joint, elbow, end) in enumerate(arms):
        x, y, z, radius = stem[joint]
        branch(m, rng, Vector((x, y, z)), Vector(elbow), Vector(end), .68*radius, i, shape)
