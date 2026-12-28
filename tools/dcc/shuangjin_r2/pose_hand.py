"""Finger shapes, and grips that close until the skin meets the thing it holds.

A shape lists what a hand does on its own. A grip adds where the held thing
sits in the hand and how far each joint may travel. `close` turns the joints
together and stops each one when the part it moves touches a field, so a thick
shaft and a thin one end in different fists. Distances are metres, positive
outside.
"""
import numpy as np

from pose_rig import DIGITS, Hand, turn, unit

SKIN = .0002       # Gap left between skin and prop.

# Joint turns in degrees from the bind hand, knuckle to tip, then spread to the thumb side.
# Thumb: across the palm, in towards the fingers, middle joint, tip.
SHAPES = {
    'relaxed':  {'index': (14, 22, 9, 0), 'middle': (19, 28, 12, 0), 'ring': (24, 32, 14, 0),
                 'pinky': (27, 31, 14, 0), 'thumb': (16, 22, 6, 10)},
    'loose':    {'index': (8, 15, 6, 2), 'middle': (13, 20, 8, 0), 'ring': (19, 26, 10, -1),
                 'pinky': (20, 24, 10, -5), 'thumb': (10, 16, 3, 5)},
    # A hand that hangs by itself. The thumb lies beside the index finger, or both would make a ring seen from the front.
    'easy':     {'index': (5, 14, 7, 2), 'middle': (13, 22, 10, 0), 'ring': (21, 30, 14, -1),
                 'pinky': (27, 32, 14, -4), 'thumb': (-8, 8, 6, -14)},
    'heavy':    {'index': (24, 36, 16, 0), 'middle': (30, 43, 19, 0), 'ring': (33, 47, 21, 0),
                 'pinky': (35, 45, 20, 0), 'thumb': (24, 26, 10, 16)},
    'worn':     {'index': (20, 40, 22, 0), 'middle': (26, 46, 24, -1), 'ring': (30, 50, 25, -1),
                 'pinky': (27, 47, 23, -2), 'thumb': (22, 20, 14, 24)},
    'trailing': {'index': (3, 17, 8, 1), 'middle': (13, 25, 11, 0), 'ring': (22, 33, 15, 0),
                 'pinky': (29, 34, 15, -1), 'thumb': (12, 18, 4, 7)},
    'fist':     {'index': (68, 92, 46, 0), 'middle': (72, 94, 48, 0), 'ring': (75, 94, 48, 0),
                 'pinky': (76, 90, 46, 0), 'thumb': (52, 30, 26, 42)},
    'tucked':   {'index': (30, 42, 18, 0), 'middle': (34, 46, 20, 0), 'ring': (37, 48, 21, 0),
                 'pinky': (38, 46, 20, 0), 'thumb': (62, 34, 18, 22)},
    'point':    {'index': (16, 12, 5, 0), 'middle': (48, 62, 30, 0), 'ring': (57, 70, 34, 0),
                 'pinky': (60, 68, 32, 0), 'thumb': (34, 26, 16, 24)},
    'open':     {'index': (-2, 6, 2, 3), 'middle': (1, 8, 3, 0), 'ring': (4, 10, 4, -2),
                 'pinky': (5, 9, 4, -7), 'thumb': (4, 6, 0, 0)},
    'rest':     {'index': (10, 14, 6, 2), 'middle': (12, 18, 8, 0), 'ring': (15, 21, 9, -1),
                 'pinky': (16, 20, 9, -4), 'thumb': (12, 14, 4, 8)},
    'hooked':   {'index': (18, 78, 34, 0), 'middle': (20, 82, 36, 0), 'ring': (22, 82, 36, 0),
                 'pinky': (24, 78, 34, 0), 'thumb': (18, 26, 10, 14)},
}

# at: where the thing crosses the hand (towards the fingers, towards the thumb, out of the
# palm) in palm lengths. axis: its long direction in the same order. seat: the direction it
# is pushed until it touches, or none. first and last: the travel of each joint.
# across: two fingers that lead, or a finger and a place in the hand where the tail lies. They take their first shape and the thing is laid across their pads, so the
# grip fits any build of hand; at and axis then do nothing. The thumb looks for the place across from them.
# pads: digits that lay the pad of the tip on the thing. The others wrap it or, in `free`, keep a shape.
GRIPS = {
    # A shaft across the palm, from the web of the index finger to the heel of the hand.
    'power': {
        'at': (.98, -.02, .5), 'axis': (.16, 1., 0.), 'seat': (0., 0., -1.), 'pads': ('thumb',),
        'first': {'index': (10, 18, 8, 0), 'middle': (12, 20, 8, 0), 'ring': (14, 22, 8, 0),
                  'pinky': (16, 22, 8, 0), 'thumb': (10, 14, 16, 26)},
        'last': {'index': (92, 112, 78, 0), 'middle': (94, 114, 80, 0), 'ring': (96, 114, 80, 0),
                 'pinky': (98, 112, 78, 0)}},
    # The same with the index finger laid along the shaft, for tools that point.
    'guide': {
        'at': (.96, -.04, .5), 'axis': (.5, 1., 0.), 'seat': (0., 0., -1.), 'pads': ('index', 'thumb'),
        'first': {'index': (14, 18, 8, 6), 'middle': (6, 16, 6, 0), 'ring': (8, 18, 6, 0),
                  'pinky': (10, 18, 6, 0), 'thumb': (6, 4, 10, 16)},
        'last': {'middle': (94, 114, 80, 0), 'ring': (96, 114, 80, 0), 'pinky': (98, 112, 78, 0)}},
    # A writing brush upright in the hollow hand: thumb and index carry it, the middle finger steadies it, the others are closed.
    'pen': {
        'at': (1.13, .36, .74), 'axis': (-.16, 1., -.12), 'seat': None, 'across': ('index', 'middle'),
        'pads': ('index', 'middle', 'thumb'),
        'first': {'index': (26, 48, 26, 1), 'middle': (29, 52, 28, 0), 'thumb': (-9, 27, 2, 4)},
        'free': {'ring': (64, 82, 32, -1), 'pinky': (72, 90, 34, -4)}},
    # A drill or awl held like a pencil, its tail over the web of the thumb.
    'tool': {
        'at': (1.2, .4, .82), 'axis': (-.52, .24, -.7), 'seat': None, 'across': ('index', (.46, .52, .16)),
        'pads': ('index', 'middle', 'thumb'),
        'first': {'index': (38, 36, 14, 2), 'middle': (42, 44, 18, 1), 'thumb': (-4, 22, 12, 10)},
        'free': {'ring': (48, 54, 24, 0), 'pinky': (52, 56, 24, -1)}},
    # A thin thing between the pads of thumb and index finger.
    'pinch': {
        'at': (1.2, .36, .74), 'axis': (.5, .3, .8), 'seat': None, 'pads': ('index', 'thumb'),
        'first': {'index': (30, 48, 24, 0), 'thumb': (4, 6, 8, 16)},
        'free': {'middle': (34, 44, 18, -1), 'ring': (36, 44, 18, -1), 'pinky': (34, 40, 16, -3)}},
    # A round body in the bowl of the hand.
    'cup': {
        'at': (1.05, .04, 1.2), 'axis': (-.1, .95, .3), 'seat': (-.12, 0., -1.), 'pads': ('thumb',),
        'first': {'index': (-16, 0, 0, 8), 'middle': (-16, 0, 0, 2), 'ring': (-16, 0, 0, -4),
                  'pinky': (-16, 0, 0, -10), 'thumb': (4, -14, 0, 4)},
        'last': {'index': (70, 76, 50, 8), 'middle': (70, 76, 50, 2), 'ring': (70, 76, 50, -4),
                 'pinky': (70, 74, 48, -10)}},
    # A tray, book or frame on the open fingers, thumb over its edge.
    'flat': {
        'at': (1., 0., .5), 'axis': (0., 0., 1.), 'front': (1., 0., 0.), 'seat': (0., 0., -1.),
        'against': ('hand', 'index', 'middle', 'ring', 'pinky'), 'pads': ('thumb',),
        'first': {'index': (-22, -4, -2, 3), 'middle': (-22, -4, -2, 0), 'ring': (-22, -4, -2, -3),
                  'pinky': (-22, -4, -2, -7), 'thumb': (6, 0, 4, 6)},
        'last': {'index': (30, 34, 20, 3), 'middle': (30, 34, 20, 0), 'ring': (30, 34, 20, -3),
                 'pinky': (30, 34, 20, -7)}},
    # A raised rim. The palm slopes down, four fingers lift the base and the thumb curls down over the brass.
    'tray': {
        'at': (1.4943, -.3146, .5004), 'axis': (-.2331, .3126, .9209), 'front': (.932, -.1985, .3033), 'seat': None,
        'wrap': {'index': ((-16, 1, 2, 4), (1, 4, 3, 4)), 'middle': ((-11, 2, 2, 1), (7, 5, 4, 1)),
                 'ring': ((-7, 3, 2, -2), (11, 6, 4, -2)), 'pinky': ((-2, 4, 2, -6), (15, 7, 5, -6)),
                 'thumb': ((23, -22, 9, 18), (31, -18, 14, 18), .0004)}},
    # A strap or rope on the bent fingers, thumb over it.
    'hook': {
        'at': (1.2, 0., .42), 'axis': (0., 1., 0.), 'seat': (0., 0., -1.), 'against': ('index_01', 'middle_01', 'ring_01'),
        'pads': ('thumb',),
        'first': {'index': (6, 20, 8, 0), 'middle': (8, 22, 8, 0), 'ring': (10, 22, 8, 0),
                  'pinky': (12, 22, 8, 0), 'thumb': (6, 6, 12, 20)},
        'last': {'index': (88, 112, 74, 0), 'middle': (90, 112, 74, 0), 'ring': (92, 112, 74, 0),
                 'pinky': (92, 110, 72, 0)}},
}
# How far each joint of a digit may go when it looks for a place for its pad.
RANGE = {'thumb': ((-30, 48), (-28, 42), (-12, 62), (-14, 74)),
         'index': ((-18, 88), (-4, 108), (-4, 74), (-9, 12)),
         'middle': ((-18, 90), (-4, 110), (-4, 76), (-6, 6)),
         'ring': ((-18, 92), (-4, 110), (-4, 76), (-8, 6)),
         'pinky': ((-18, 94), (-4, 108), (-4, 74), (-14, 6))}


class Lathe:
    """A round thing: origin, axis and (height, radius) rows from one end to the other."""

    def __init__(self, origin, axis, rows):
        self.origin, self.axis = np.asarray(origin, dtype='d'), unit(axis)
        rows = np.asarray(rows, dtype='d')
        self.rows = np.concatenate(([[rows[0, 0], 0.]], rows, [[rows[-1, 0], 0.]]))

    def distance(self, points):
        d = points - self.origin
        z = d @ self.axis
        r = np.linalg.norm(d - z[:, None] * self.axis, axis=1)
        q = np.stack((z, r), axis=1)
        a, b = self.rows[:-1], self.rows[1:]
        ab = b - a
        t = np.clip(((q[:, None] - a) * ab).sum(axis=2) / np.maximum((ab ** 2).sum(axis=1), 1e-18), 0., 1.)
        near = np.linalg.norm(q[:, None] - a - t[:, :, None] * ab, axis=2).min(axis=1)
        zz, rr = self.rows[1:-1].T
        inside = (z > zz[0]) & (z < zz[-1]) & (r < np.interp(z, zz, rr))
        return np.where(inside, -near, near)

    def moved(self, m):
        out = object.__new__(Lathe)
        out.origin, out.axis, out.rows = m[:3, :3] @ self.origin + m[:3, 3], m[:3, :3] @ self.axis, self.rows
        return out


class Box:
    """A block with a frame matrix and half sizes."""

    def __init__(self, matrix, half):
        self.m, self.half = np.asarray(matrix, dtype='d'), np.asarray(half, dtype='d')

    def distance(self, points):
        q = abs((points - self.m[:3, 3]) @ self.m[:3, :3]) - self.half
        return np.linalg.norm(np.maximum(q, 0.), axis=1) + np.minimum(q.max(axis=1), 0.)

    def moved(self, m):
        return Box(m @ self.m, self.half)


class Surface:
    """Any mesh, for cloth, straps and the hand itself.

    A cut-out patch has an open rim, where the side of a point is unknown. Nothing can be
    deeper inside than `thick`, so such points count as outside. `sure` asks for a second opinion by rays, for
    whole props only: an open patch cannot answer.
    """

    def __init__(self, points, triangles, reach=.05, thick=None, sure=False):
        from mathutils.bvhtree import BVHTree
        used, faces = np.unique(np.asarray(triangles).ravel(), return_inverse=True)
        self.points, self.faces, self.reach = points[used], faces.reshape(-1, 3), reach
        self.thick, self.sure = thick or reach, sure
        self.tree = BVHTree.FromPolygons(self.points.tolist(), self.faces.tolist(), all_triangles=True)

    def __getstate__(self):
        """For pickle. The search tree cannot be stored and is built again."""
        return self.points, self.faces, self.reach, self.thick, getattr(self, 'sure', False)

    def __setstate__(self, state):
        self.__init__(*state[:4])
        self.sure = state[4]

    def distance(self, points):
        out = np.full(len(points), self.reach)
        for i, p in enumerate(points.tolist()):
            hit, normal, _, d = self.tree.find_nearest(p, self.reach)
            if hit is not None:
                side = sum((a - b) * n for a, b, n in zip(p, hit, normal))
                if abs(side) < .98 * d:
                    # The nearest place is an edge or a corner. Of the faces that meet there, the one seen most squarely decides.
                    side = max((sum((a - b) * n for a, b, n in zip(p, hit, row[1]))
                                for row in self.tree.find_nearest_range(hit, 1e-6)), key=abs, default=side)
                    side = side if abs(side) > .5 * d else d        # Beside an open rim. Nobody can tell, so outside.
                out[i] = d if side >= 0. or d > self.thick or self.sure and d > .002 and not self.holds(p) else -d
        return out

    def holds(self, p):
        """Whether a point is really inside. Beside a rim or a cord the nearest triangle may look the other way."""
        votes = 0
        for way in np.concatenate((np.eye(3), -np.eye(3))):
            hit, normal, _, _ = self.tree.ray_cast(p, way.tolist())
            votes += hit is not None and float(np.dot(normal, way)) > 0.
        return votes > 3


class Shape:
    """The real mesh of a tool, which may be flat or bent. It stays in its own space and is moved by a matrix."""

    def __init__(self, points, triangles, m=None):
        self.skin = points if isinstance(points, Surface) else Surface(points, triangles, .09, .02)
        self.m = np.eye(4) if m is None else m

    def distance(self, points):
        return self.skin.distance((np.asarray(points) - self.m[:3, 3]) @ self.m[:3, :3])

    def moved(self, m):
        return Shape(self.skin, None, m @ self.m)


def tray_field(parts):
    """Keep the hollow inside the lip and the narrow brass rim where the thumbs come down."""
    points, triangles = [], []
    for part in parts:
        if part.name in ('Tray', 'Tray rim'):
            start = len(points)
            points.extend(part.verts)
            for face in part.faces:
                triangles.extend((start + face[0], start + a, start + b) for a, b in zip(face[1:], face[2:]))
    return Shape(np.asarray(points, 'd'), np.asarray(triangles, 'i'))


def tray_support(skin, field):
    """Check each hand, including the one supporting a tray bound to the other wrist."""
    v = (skin.posed() - field.m[:3, 3]) @ field.m[:3, :3]
    # A sloping thumb triangle can nick the brass even when its corners clear it.
    if field.skin.tree.overlap(Surface(v, skin.triangles).tree):
        raise ValueError(f'Hand {skin.tail} cuts through the tray')
    d = field.skin.distance(v)
    z = field.skin.points[:, 2]
    above, below = v[:, 2] >= z.max(), v[:, 2] <= z.min()
    gaps = {}
    for digit in DIGITS:
        tip = skin.part(digit + '_03')
        side = above if digit == 'thumb' else below
        gaps[digit] = float(d[tip][side[tip]].min(initial=field.skin.reach))
    mm = {digit: round(1000. * value, 3) for digit, value in gaps.items()}
    if d.min() < 0. or gaps['thumb'] > .0008 or sum(gaps[k] <= .0008 for k in DIGITS[1:]) < 3:
        raise ValueError(f'Tray grip {skin.tail} needs a thumb over the rim and three fingers beneath the base, gaps in mm {mm}')
    return mm


class Union:
    def __init__(self, fields):
        self.fields = list(fields)

    def distance(self, points):
        return np.min([f.distance(points) for f in self.fields], axis=0)

    def moved(self, m):
        return Union([f.moved(m) for f in self.fields])


class Soft:
    """A field that gives way a little, as one finger does to another."""

    def __init__(self, field, give=.0018):
        self.field, self.give = field, give

    def distance(self, points):
        return self.field.distance(points) + self.give


class Skin:
    """The skinned vertices of one hand, sorted by the joint that carries them."""

    def __init__(self, rig, tail, points, ids, weights, triangles):
        self.rig, self.tail, self.hand = rig, tail, Hand(rig, tail)
        names = np.array(rig.names)
        mine = np.array([n.endswith('_' + tail) and (n.startswith(DIGITS) or n == 'hand_' + tail)
                         for n in names])
        share = np.where(mine[ids], weights, 0.).sum(axis=1)
        self.index = np.flatnonzero(share > .5)
        local = np.full(len(points), -1)
        local[self.index] = np.arange(len(self.index))
        self.points, self.ids, self.weights = points[self.index], ids[self.index], weights[self.index]
        self.owner = names[self.ids[np.arange(len(self.index)), self.weights.argmax(axis=1)]]
        inside = (local[triangles] >= 0).all(axis=1)
        self.triangles = local[triangles[inside]]

    def part(self, *starts):
        """Vertices carried by joints with these name starts."""
        return np.flatnonzero(np.char.startswith(self.owner.astype(str), starts[0]) if len(starts) == 1
                              else np.any([np.char.startswith(self.owner.astype(str), s) for s in starts], axis=0))

    def posed(self, part=slice(None)):
        return self.rig.skin(self.points[part], self.ids[part], self.weights[part])

    def field(self, *starts):
        """The posed surface of some parts of this hand as something to touch."""
        keep = np.zeros(len(self.index), dtype=bool)
        keep[self.part(*starts)] = True
        return Surface(self.posed(), self.triangles[keep[self.triangles].all(axis=1)], .03, .007)


def bend(skin, digit, angles):
    """Set the joints of one digit. The last of a finger's four numbers spreads it sideways."""
    rig, hand = skin.rig, skin.hand
    chain, _ = hand.joints[digit]
    axis = hand.flex_axis(digit)
    if digit == 'thumb':
        across, inward, middle, tip = angles
        base = turn(np.cross(hand.side, hand.palm), across) @ turn(np.cross(hand.side, hand.along), inward)
        turns = (base, turn(axis, middle), turn(axis, tip))
    else:
        knuckle, middle, tip, spread = angles
        turns = (turn(np.cross(hand.along, hand.side), spread) @ turn(axis, knuckle),
                 turn(axis, middle), turn(axis, tip))
    for name, r in zip(chain, turns):
        rig.set(name, r)


def shape(skin, name, rng=None, curl=1., noise=5.):
    """A free hand. The same shape never comes out twice when a generator is given."""
    table = SHAPES[name] if isinstance(name, str) else {**SHAPES['relaxed'], **name}
    mood = 1. if rng is None else 1. + rng.normal(0., .07)
    out = {}
    for digit in DIGITS:
        a = np.array(table[digit], dtype='d')
        flex = slice(0, 4) if digit == 'thumb' else slice(0, 3)
        a[flex] *= curl * mood
        if rng is not None:
            own = rng.normal(0., noise)
            a[flex] += own * np.array((.8, 1., .5, .5))[flex] + rng.normal(0., .25 * noise, 4)[flex]
            if digit != 'thumb':
                a[3] += rng.normal(0., 1.1)
        out[digit] = a
        bend(skin, digit, a)
    return out


OPEN = np.array((-20., -5., -5.))


def close(skin, digit, field, first, last, gap=SKIN, step=.02):
    """Close one finger on a field. Joints behind a part that touches stop, the rest go on.

    t runs from -1, the finger bent back, through 0, where the grip starts, to 1, its last angle.
    """
    first, last = np.array(first, dtype='d'), np.array(last, dtype='d')
    parts = [skin.part(name) for name in skin.hand.joints[digit][0]]
    # The base of a digit stretches over the knuckle. Judge each part by what it carries alone.
    parts = [p[skin.weights[p].max(axis=1) > .62] for p in parts]

    def place(t):
        a = first.copy()
        a[:3] += np.where(t >= 0., (last - first)[:3] * t, (first[:3] - OPEN) * t)
        bend(skin, digit, a)
        return a

    def gaps():
        return np.array([field.distance(skin.posed(p)).min() if len(p) else 1. for p in parts])

    t = np.zeros(3)
    place(t)
    while gaps().min() < gap and t[0] > -1.7:
        t -= .05
        place(t)
    free = np.ones(3, dtype=bool)
    while free.any() and t[free].min() < 1.:
        new = np.where(free, np.minimum(t + step, 1.), t)
        place(new)
        if not (gaps() < gap).any():
            t = new
            continue
        lo, hi = t.copy(), new
        for _ in range(7):
            middle = .5 * (lo + hi)
            place(middle)
            if (gaps() < gap).any():
                hi = middle
            else:
                lo = middle
        t = lo
        place(hi)
        stop, was = np.flatnonzero(gaps() < gap), free.copy()
        free[:(stop.max() if len(stop) else 2) + 1] = False
        if (free == was).all():
            # A part that already rests is dragged in by the next joint. That joint stops too.
            free[np.flatnonzero(free)[0]] = False
    return place(t), gaps()


def pad(skin, digit, at=.55):
    """Vertices on the soft side of a digit's tip and the bind direction they face. `at` runs from its last joint to its end."""
    chain, pts = skin.hand.joints[digit]
    way = unit(pts[3] - pts[2])
    out = np.cross(skin.hand.flex_axis(digit), way)
    tip = skin.part(chain[2])
    q = skin.points[tip] - (pts[2] + at * (pts[3] - pts[2]))
    near = (q @ out > .15 * np.max(q @ out)) & (abs(q @ way) < (.5 if at < .6 else .25) * np.linalg.norm(pts[3] - pts[2]))
    return tip[near], out


FORE = 1.          # The end of a finger pad, so the finger does not reach past a thin shaft and leaves room for the thumb.


def across(skin, digits, angles, field, gap=SKIN):
    """A frame for a thin shaft that touches the pads of bent fingers: +Z to the first one, +X out of the pads.

    With a place in the hand as the second, +Z runs from the finger to that place, as a pencil lies in the hand.
    """
    for digit, a in angles.items():
        bend(skin, digit, a)
    spots, ways, touched = [], [], []
    for digit in digits:
        if not isinstance(digit, str):
            spots.append(skin.hand.point(*digit))
            continue
        soft, out = pad(skin, digit, FORE)
        way = skin.rig.rotation(skin.hand.joints[digit][0][2]) @ out
        v = skin.posed(soft)
        high = v @ way
        spots.append(v[high > high.max() - .0012].mean(axis=0))
        ways.append(way)
        touched.append(digit)
    pencil = len(touched) < 2
    pts = np.concatenate([skin.posed(skin.part(d)) for d in touched])
    steps = np.arange(-.004, .03, .00025)

    def drawn(tail):
        """The frame for one place of the tail, drawn back until the shaft only just touches the fingers."""
        z = unit(tail - spots[0] if pencil else spots[0] - spots[1])
        x = sum(ways)
        m = np.eye(4)
        m[:3, 2], m[:3, 0] = z, unit(x - z * (x @ z))
        m[:3, 1] = np.cross(m[:3, 2], m[:3, 0])
        m[:3, 3] = spots[0] if pencil else .5 * (spots[0] + spots[1])
        start = m[:3, 3].copy()
        for s in steps:
            m[:3, 3] = start + s * m[:3, 0]
            if field.moved(m).distance(pts).min() >= gap:
                break
        return m

    m = drawn(spots[1])
    if pencil:
        # The tail lies on the skin between thumb and finger. Lift it until it does.
        rest = skin.posed(skin.part('hand', *(d + '_metacarpal' for d in DIGITS), *(d + '_01' for d in DIGITS[1:])))
        up = skin.hand.direction(0., 1., .7)
        for lift in np.arange(.0005, .03, .0005):
            if field.moved(m).distance(rest).min() >= gap:
                break
            m = drawn(spots[1] + lift * up)
    return m


def lay(skin, digit, field, start, gap=SKIN, ease=.7, spot=None, at=.55, on=None):
    """Bring the pad of one digit onto a field, near `spot` if given, without pushing any part of the digit through it.

    on: the part of the field that the pad has to reach. The rest, such as the neighbouring fingers, is only in the way.
    """
    reached = (lambda d, v: d[here].min()) if on is None else (lambda d, v: on.distance(v[here]).min())
    x0 = np.array(start, dtype='d')
    low, high = np.array(RANGE[digit], dtype='d').T
    span = np.array((26., 26., 34., 34.) if digit == 'thumb' else (30., 34., 24., 5.))
    soft, out = pad(skin, digit, at)
    # The ball of the thumb gives way a little when it leans on something.
    base = skin.hand.joints[digit][0][0]
    every = skin.part(digit)
    give = np.where(skin.owner[every] == base, .0012, 0.)
    tip = skin.hand.joints[digit][0][2]
    here = np.searchsorted(every, soft)

    def cost(x):
        bend(skin, digit, x)
        v = skin.posed(every)
        d = field.distance(v)
        away = skin.rig.rotation(tip) @ out
        middle = v[here].mean(axis=0)
        slope = field.distance(np.stack((middle, middle + .002 * away)))
        facing = np.clip((slope[0] - slope[1]) / .002, -1., 1.)
        into = max(0., gap - (d + give).min())
        off = 0. if spot is None else 160. * max(0., np.linalg.norm(middle - spot) - .009)
        return (off + 300. * into + 1000. * max(0., reached(d, v) - gap) * 1.4 + 3.5 * (1. - facing)
                + ease * (((x - x0) / span) ** 2).sum())

    rng = np.random.default_rng(11)
    # Look widely first, because a pad can be caught on the wrong side of a shaft.
    tries = [x0] + [x0 + span * m for m in SPREAD]
    tries = [np.clip(x, low, high) for x in tries]
    scores = [cost(x) for x in tries]
    best, value = tries[int(np.argmin(scores))], min(scores)
    step = .8
    for _ in range(26):
        before = value
        for m in (*np.eye(4), *-np.eye(4), *unit_rows(rng.normal(size=(4, 4)))):
            x = np.clip(best + step * .5 * span * m, low, high)
            c = cost(x)
            if c < value:
                best, value = x, c
        # Creeping along a crease is not progress. Take shorter steps instead.
        if value > .97 * before:
            step *= .5
            if step < .015:
                break
    def posed_middle(x):
        bend(skin, digit, x)
        return skin.posed(every)[here].mean(axis=0)

    def apart(x):
        """Distance of the pad while the digit is clear, infinite when some part of it is inside."""
        bend(skin, digit, x)
        v = skin.posed(every)
        d = field.distance(v)
        return reached(d, v) if (d + give).min() >= 0. else np.inf

    def settle(x):
        """Move the digit clear the shortest way, then bring the pad back along whatever path stays clear."""
        value = apart(x)
        for wide in (.06, .12, .2, .32, .5, .8):
            if np.isfinite(value):
                break
            moves = [np.clip(x + wide * span * m, low, high) for m in rng.normal(size=(24, 4))]
            found = [apart(m) for m in moves]
            value, x = min(found), moves[int(np.argmin(found))]
        step, reach_ = .3, 0. if spot is None else max(np.linalg.norm(posed_middle(x) - spot), .012) + .002
        while step > .004 and np.isfinite(value) and value > 2. * gap:
            moves = [np.clip(x + step * .5 * span * m, low, high)
                     for m in (*np.eye(4), *-np.eye(4), *unit_rows(rng.normal(size=(10, 4))))]
            found = [apart(m) for m in moves]
            if spot is not None:
                # Do not wander along the shaft for the last bit of contact.
                found = [f if np.linalg.norm(posed_middle(m) - spot) < reach_ else np.inf for f, m in zip(found, moves)]
            if min(found) < value - 1e-6:
                x, value = moves[int(np.argmin(found))], min(found)
            else:
                step *= .6
        return value, x

    # Another start may reach the thing where the first one is caught on a neighbouring finger.
    value, x = settle(best)
    for k in np.argsort(scores)[:10 if spot is None else 36]:
        if value < (.0006 if spot is None else .0003):
            break
        other, y = settle(tries[k])
        if other < value - 1e-4:
            value, x = other, y
    bend(skin, digit, x)
    return x


SPREAD = np.array([(a, b, c, c) for a in (-1.1, -.4, .3, 1.) for b in (-1.1, -.4, .3, 1.) for c in (-.5, .3, 1.)])


def unit_rows(v):
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def seat(skin, field, parts, way, gap=SKIN, far=.12):
    """How far a held thing must move along way until it touches these parts of the hand.

    The field starts clear of the hand. The skin is tested instead of the field, moved the other way.
    """
    pts = np.concatenate([skin.posed(skin.part(p)) for p in parts])
    way = unit(way)
    lo, hi = -far, far
    # Find the first touch on the way in from the outside.
    steps = np.linspace(-far, far, 97)
    for a, b in zip(steps, steps[1:]):
        if field.distance(pts - way * b).min() < gap:
            lo, hi = a, b
            break
    else:
        raise ValueError('The held thing never meets the palm')
    for _ in range(14):
        m = .5 * (lo + hi)
        if field.distance(pts - way * m).min() < gap:
            hi = m
        else:
            lo = m
    return way * lo


def press(skin, field, limit=.003):
    """Flatten skin that sinks into a held thing against its surface, as a soft pad does.

    Returns the moves in bind space for the vertices of the hand, and the deepest one.
    """
    v = skin.posed()
    d = field.distance(v)
    inside = np.flatnonzero((d < 0.) & (d > -limit))
    if not len(inside):
        return None, 0.
    p, e = v[inside], 2e-4
    slope = np.stack([field.distance(p + e * axis) - field.distance(p - e * axis) for axis in np.eye(3)], axis=1)
    move = unit_rows(slope + 1e-12) * (1e-4 - d[inside])[:, None]
    # From posed space back to the bind mesh, one joint matrix mix per vertex.
    mix = np.einsum('vk,vkij->vij', skin.weights[inside], skin.rig.world()[skin.ids[inside]][:, :, :3, :3])
    out = np.zeros_like(v)
    out[inside] = np.linalg.solve(mix, move[:, :, None])[:, :, 0]
    return out, float(-d[inside].min())


def report(skin, field):
    """Contact of every digit and the deepest point of the hand inside the field, in millimetres."""
    out = {}
    d = field.distance(skin.posed())
    for digit in (*DIGITS, 'hand'):
        part = skin.part(digit) if digit != 'hand' else np.flatnonzero(
            np.char.startswith(skin.owner.astype(str), 'hand')
            | (np.char.find(skin.owner.astype(str), 'metacarpal') >= 0))
        out['palm' if digit == 'hand' else digit] = round(1000. * float(d[part].min()), 2)
    return {'gap_mm': out, 'deepest_mm': round(1000. * float(max(0., -d.min())), 2),
            'touching_points': int((d < .0012).sum())}
