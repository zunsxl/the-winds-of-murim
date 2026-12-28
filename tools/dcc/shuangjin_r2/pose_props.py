"""Things held in the hands: pieces of the first-pass Equipment, new models, or an object from Costume.

A prop in pose.json:

  "glaive": {
    "hand": "r", "grip": "power",          grip: a name in pose_hand.GRIPS
    "islands": [27, 28, ...],               pieces of the pinned Equipment by island number, or
    "piece": "brush",                       a model from MAKERS or a name in ctx.notes["pieces"]
    "axis": {"island": 27}                  the island whose long line is the prop's axis. "ring": 28 for a
                                            lathe with rows of 28 points. "flip": true to point it down,
                                            "flat": true for the way a flat piece faces. "islands": [6, 12] for several pieces together
    "stretch": {"at": .7, "by": .3}         lengthen the shaft above a height from its lower end
    "grip_at": .93                          where the hand holds it, from the lower end
    "held": [40]                            only these islands lie in the hand, such as the bail of a lantern
    "real": true                            close the hand on the real mesh and not on a round body, for flat handles
    "on": {"prop": "tray", "at": [x, y, z], "axis": [0, 0, 1], "front": [1, 0, 0]}   stands on another prop, in its space
    "planted": true                         the lower end stands on the ground, so the hand's height sets grip_at
    "roll": 90, "fit": {...}, "free": {...} turn in the hand, changes to the grip, digits that stay open
    "kg": 2.4, "grounded": 1.               its pull on the balance, less what the ground carries
  }
  "clear": [19, 20]                         pinned islands to delete, such as an empty holder
  "hung": {...}                             gear moved to another place on the body, see `hang`

A prop keeps full weight on the hand joint, so it never slides.
"""
from math import cos, pi, sin, tau
import shutil

import numpy as np

import core
import pose_hand as hands
from pose_rig import frame, unit

# The shared slot for each stuff a new prop is made of.
SLOT = {'cloth': 'Hemp', 'hemp': 'Hemp', 'cord': 'Rope', 'straw': 'Rope', 'paper': 'Linen', 'silk': 'Silk', 'wood': 'Timber',
        'bamboo': 'Timber', 'leather': 'Leather', 'horn': 'Lacquer', 'lacquer': 'Lacquer', 'jade': 'Ceramic',
        'ceramic': 'Ceramic', 'stone': 'Ceramic', 'brass': 'Bronze', 'silver': 'Iron', 'iron': 'Iron'}
WEAR = .2


# ---------------------------------------------------------------- pieces of a mesh

def islands(obj):
    """Island number of every vertex, counted in vertex order as the first pass wrote its parts."""
    count = len(obj.data.vertices)
    e = np.empty(2 * len(obj.data.edges), dtype='i')
    obj.data.edges.foreach_get('vertices', e)
    a, b = e.reshape(-1, 2).T
    label = np.arange(count)
    while True:
        low = np.minimum(label[a], label[b])
        new = label.copy()
        np.minimum.at(new, a, low)
        np.minimum.at(new, b, low)
        new = new[new]
        if np.array_equal(new, label):
            break
        label = new
    return np.unique(label, return_inverse=True)[1]


def pinned(p, part):
    """A mesh object of the pinned rig, handed to a function and removed again."""
    import bpy
    # Blender will not append from the file it has open, so read a copy.
    copy = core.WORK / 'rig' / 'islands' / f'{p.i:02d}_{part}.blend'
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(core.PINNED_ART / 'rig' / (p.stem + '.blend'), copy)
    try:
        with bpy.data.libraries.load(str(copy)) as (src, dst):
            dst.objects = [f'{p.stem}_{part}']
        obj, = dst.objects
        yield obj
        mesh = obj.data
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(mesh)
    finally:
        copy.unlink()


def pinned_table(p):
    """Vertex count and centre of each island in the pinned Equipment, measured once."""
    cache = core.WORK / 'rig' / 'islands' / f'{p.i:02d}.npz'
    if not cache.is_file():
        for obj in pinned(p, 'Equipment'):
            label, v = islands(obj), core.vertices(obj)
        size = np.bincount(label)
        np.savez(cache, size=size, centre=np.stack([np.bincount(label, v[:, k]) for k in range(3)], axis=1)
                 / size[:, None])
    data = np.load(cache)
    return data['size'], data['centre']


def match(size, centre, now, middle, near=.002):
    """{pinned island: today's island}. Costume may slide a whole group of gear, which shows as one shift shared by many."""
    out, left = {}, set(range(len(now)))

    def take(shift, wanted, least):
        found = {}
        for k in wanted:
            free = np.array([j for j in sorted(left - set(found.values())) if now[j] == size[k]], int)
            if len(free):
                gap = np.linalg.norm(middle[free] - centre[k] - shift, axis=1)
                if gap.min() < near:
                    found[k] = int(free[gap.argmin()])
        if len(found) >= least:
            out.update(found)
            left.difference_update(found.values())
        return len(found) >= least

    take(0., range(len(size)), 1)
    while True:
        lost = [k for k in range(len(size)) if k not in out]
        pairs = np.array([middle[j] - centre[k] for k in lost for j in sorted(left) if now[j] == size[k]])
        if not len(pairs):
            return out
        votes = (np.linalg.norm(pairs[:, None] - pairs[None], axis=2) < near).sum(axis=1)
        if votes.max() < 3 or not take(pairs[votes.argmax()], lost, 3):
            return out


def find(ctx, numbers):
    """Vertices of pinned islands in today's Equipment, whatever other stages removed.

    The table lives in ctx.notes. place() carries it along when it deletes pieces, so that props in a hand stay known.
    After any other change of the mesh it is made again from where the pieces lie.
    """
    table = ctx.notes.get('islands')
    if table is None or ctx.notes.get('gear_points') != len(ctx.gear.data.vertices):
        size, centre = pinned_table(ctx.p)
        label, v = islands(ctx.gear), core.vertices(ctx.gear)
        now = np.bincount(label)
        middle = np.stack([np.bincount(label, v[:, k]) for k in range(3)], axis=1) / now[:, None]
        table = {k: np.flatnonzero(label == j) for k, j in match(size, centre, now, middle).items()}
        ctx.notes['islands'], ctx.notes['gear_points'] = table, len(v)
    return {k: table[k] for k in numbers if k in table}


def axis_of(points, ring=None, flat=False):
    """Origin and direction of a tube, or of a lathe with rows of ring points, or straight out of a flat piece."""
    if ring:
        rows = points.reshape(-1, ring, 3).mean(axis=1)
        points = rows
    middle = points.mean(axis=0)
    _, _, v = np.linalg.svd(points - middle, full_matrices=False)
    way = v[-1 if flat else 0]
    return middle, way if way[2] >= 0. else -way


def profile(points, tri, low, high, step=.003):
    """(height, radius) rows of a thing around its +Z axis, from the edges that cross each height."""
    a, b = points[tri], points[np.roll(tri, -1, axis=1)]
    a, b = a.reshape(-1, 3), b.reshape(-1, 3)
    rows = []
    for z in np.arange(low, high + step * .5, step):
        hit = (a[:, 2] - z) * (b[:, 2] - z) <= 0.
        hit &= abs(a[:, 2] - b[:, 2]) > 1e-9
        if not hit.any():
            continue
        t = ((z - a[hit, 2]) / (b[hit, 2] - a[hit, 2]))[:, None]
        q = a[hit] + t * (b[hit] - a[hit])
        rows.append((z, float(np.hypot(q[:, 0], q[:, 1]).max())))
    return np.array(rows)


def of_mesh(obj, index, frame, spec):
    """Points of a piece in its own space, with its triangles, held at the lower end's zero."""
    v = core.vertices(obj)[index]
    local = (v - frame[:3, 3]) @ frame[:3, :3]
    tri = np.empty(3 * len(obj.data.loop_triangles), dtype='i')
    obj.data.loop_triangles.foreach_get('vertices', tri)
    place = np.full(len(obj.data.vertices), -1)
    place[index] = np.arange(len(index))
    tri = place[tri.reshape(-1, 3)]
    tri = tri[(tri >= 0).all(axis=1)]
    local[:, 2] -= local[:, 2].min()
    if 'stretch' in spec:
        local[local[:, 2] > spec['stretch']['at'], 2] += spec['stretch']['by']
    return local, tri


# ---------------------------------------------------------------- new models

def _model():
    from geometry import Model
    m = Model()
    m.anchor('hand')
    return m


def _brush(size=1.):
    """A scribe's brush, tip down, held a hand's breadth above the hairs."""
    m = _model()
    low, top = -.088 * size, .115 * size
    m.lathe('Brush handle', 'bamboo:7A5A34', (0., 0., 0.),
            [(.0043, low), (.0046, low + .05), (.0046, top - .012), (.0039, top - .002), (.002, top)], 16)
    m.lathe('Horn ferrule', 'horn:2A211D', (0., 0., 0.),
            [(.0041, low - .006), (.0056, low - .004), (.0056, low + .013), (.0044, low + .016)], 16)
    m.lathe('Inked hairs', 'leather:14110F', (0., 0., 0.),
            [(.0002, low - .034), (.0011, low - .029), (.0033, low - .019), (.0045, low - .01), (.0041, low - .004)], 14)
    m.tube('Hanging loop', 'cord:4E2529', [(.0008, 0., top - .004), (.004, 0., top + .008), (0., 0., top + .016),
                                          (-.004, 0., top + .008), (-.0008, 0., top - .004)], .0007, 6)
    rows = [(low - .006, .0056), (low + .013, .0056), (low + .016, .0044), (low + .05, .0046), (top, .0046)]
    return m.parts, hands.Lathe((0, 0, 0), (0, 0, 1), rows)


def _drill(size=1.):
    """A pot mender's hand drill: waxed spindle, clay flywheel, wound cord, brass chuck and a fine bit."""
    m = _model()
    wood, iron = 'wood:5E3E26', 'iron:5A5852'
    m.lathe('Spindle', wood, (0., 0., 0.), [
        (.0062, -.052), (.0072, -.040), (.0066, -.018), (.0072, .012), (.0064, .05), (.0058, .126),
        (.0066, .142), (.0084, .148), (.0084, .157), (.0052, .163)], 16)
    m.lathe('Brass chuck', 'brass:8A6A34', (0., 0., 0.), [
        (.0042, -.079), (.0058, -.076), (.0058, -.066), (.0078, -.060), (.0078, -.050), (.0064, -.047)], 16)
    m.lathe('Bit', iron, (0., 0., 0.), [(.0003, -.118), (.0016, -.112), (.0011, -.106), (.0013, -.08), (.0042, -.077)], 10)
    m.lathe('Clay flywheel', 'ceramic:6B5140', (0., 0., .098), [
        (.0062, -.010), (.017, -.009), (.0245, -.004), (.0245, .003), (.018, .008), (.0062, .009)], 22)
    turns, r = 6, .0079
    m.tube('Bow cord', 'cord:6F5F45', [(r * cos(tau * k / 10), r * sin(tau * k / 10), .020 + .0021 * k / 10)
                                       for k in range(turns * 10 + 1)], .00105, 5)
    rows = [(-.079, .0058), (-.06, .0078), (-.05, .0078), (-.04, .0072), (-.018, .0066), (.012, .0072),
            (.019, .0074), (.02, .009), (.034, .009), (.035, .0068), (.086, .0062), (.088, .0245), (.108, .0245), (.109, .006), (.16, .0084)]
    return m.parts, hands.Lathe((0, 0, 0), (0, 0, 1), rows)


def _tally(size=1.):
    """An open folding tally: two boards at a shallow angle, paper leaves and a stitched spine.

    Own space: +Z out of the pages, +X to the top edge, the fold on X.
    """
    m = _model()
    half, tall, open_ = .089 * size, .205 * size, .20
    low = -.012 * size           # The lower edge sits in the crook of the thumb.
    def leaf(s, z0, z1, wide, inset, bow):
        """A slab from the fold outwards, following the curve of an opened book."""
        rows = []
        n = 9
        for z, flip in ((z0, 1.), (z1, 1.)):
            for x in (low + inset, low + tall - inset):
                rows.append([(x, s * wide * k / (n - 1), z + bow * sin(pi * min(1., (k / (n - 1)) * 1.3)) * (z1 > .006)
                              + open_ * wide * (k / (n - 1)) ** 1.35) for k in range(n)])
        lower_a, lower_b, upper_a, upper_b = rows
        ring = [lower_a, lower_b, upper_b, upper_a]
        verts, faces = [p for row in ring for p in row], []
        for j in range(4):
            a, b = j * n, (j + 1) % 4 * n
            for k in range(n - 1):
                faces.append((a + k, a + k + 1, b + k + 1, b + k))
        faces += [(0, n, 2 * n, 3 * n), (4 * n - 1, 3 * n - 1, 2 * n - 1, n - 1)]
        if s < 0:                   # mirrored, so turn the faces outward again
            faces = [f[::-1] for f in faces]
        return verts, faces
    for s in (-1., 1.):
        v, f = leaf(s, 0., .0032, half, 0., 0.)
        m.mesh('Board', 'cloth:2A3440', v, f, smooth=False)
        v, f = leaf(s, .0034, .0105, half - .004, .004, .0014)
        m.mesh('Leaves', 'paper:B7A783', v, f, smooth=False)
    m.box('Spine', 'cloth:2A3440', (low + tall * .5, 0., .0012), (tall, .010, .0034), .001)
    for k in range(4):
        x = low + tall * (.14 + .24 * k)
        m.tube('Binding thread', 'cord:8E8470', [(x, -.011, .0044), (x, -.0062, -.0012), (x, .0062, -.0012),
                                                 (x, .011, .0044)], .0007, 5)
    m.box('Ribbon tie', 'silk:5A2328', (low + tall + .012, half * .4, .012), (.036, .006, .0012), .0004)
    # Columns of writing on both leaves, thin enough to read as ink.
    rng = np.random.default_rng(3)
    for s in (-1., 1.):
        for c in range(5):
            y = s * (.014 + c * .0145) * size
            x = low + tall - .018
            while x > low + .030:
                h = float(rng.uniform(.0045, .0095))
                if not (s > 0 and c > 2):
                    z = .0116 + .0014 * sin(pi * min(1., abs(y) / (half - .004) * 1.3)) \
                        + open_ * (half - .004) * (abs(y) / (half - .004)) ** 1.35
                    m.box('Ink', 'leather:17130F', (x - h * .5, y, z - .0009), (h, .0052, .0006), 0.,
                          (s * open_ * .9, 0., 0.))
                x -= h + .0036
    boxes = []
    for s in (-1., 1.):
        for k in range(3):
            a, b = half * k / 3, half * (k + 1) / 3
            za, zb = (open_ * half * t ** 1.35 for t in (k / 3, (k + 1) / 3))
            tilt = np.arctan2(zb - za, b - a)
            frame = np.eye(4)
            frame[:3, 1] = (0., cos(tilt), s * sin(tilt))
            frame[:3, 2] = np.cross(frame[:3, 0], frame[:3, 1])
            frame[:3, 3] = (low + tall * .5, s * (a + b) * .5, (za + zb) * .5 + .0056)
            boxes.append(hands.Box(frame, (tall * .5, np.hypot(b - a, zb - za) * .5 + .0004, .0058)))
    return m.parts, hands.Union(boxes)


def _steelyard(size=1.):
    """An inspector's steelyard. The hand holds the lifting cord. The pan hangs near it, the weight out on the marked arm (+X)."""
    m = _model()
    wood, brass, cord = 'wood:33241A', 'brass:8A6A34', 'cord:5E4A36'
    beam, pan, load = -.098, -.105, .265
    m.tube('Beam', wood, [(x, 0., beam) for x in (-.135, -.12, 0., .2, .4, .53, .545)],
           (.0068, .0086, .0088, .0074, .0058, .0048, .0040), 14)
    for name, x, r in (('Pan ferrule', -.128, .0098), ('Heel ferrule', -.018, .0100), ('Tip ferrule', .533, .0060)):
        m.lathe(name, brass, (x, 0., beam), [(r - .0015, -.009), (r, -.007), (r, .007), (r - .0015, .009)], 16, rot=(0., pi / 2., 0.))
    for k in range(21):
        # The marks. Every fifth is a row of three.
        x = .045 + .023 * k
        for y in ((-.0026, 0., .0026) if k % 5 == 0 else (0.,)):
            m.ellipsoid(f'Mark {k} {y}', brass, (x, y, beam + .0086 - .0042 * (x / .53)), (.0011, .0011, .0008), 6, 4)
    m.tube('Lifting cord', cord, [(0., 0., .036), (0., 0., .01), (0., 0., -.04), (0., 0., beam + .012)], .0027, 8)
    m.ellipsoid('Lifting knot', cord, (0., 0., .041), (.0068, .0068, .0062), 12, 8)
    for k in range(5):
        a = tau * k / 5
        m.tube(f'Lifting tail {k}', cord, [(.002 * cos(a), .002 * sin(a), .045), (.006 * cos(a), .006 * sin(a), .058),
                                          (.012 * cos(a), .012 * sin(a), .060 - .003 * (k % 2))], .0010, 5)
    m.ring('Lifting ring', brass, (0., 0., beam), .0118, .0019, 20, 6, rot=(0., pi / 2., 0.))
    m.ring('Pan ring', brass, (pan, 0., beam), .0112, .0017, 20, 6, rot=(0., pi / 2., 0.))
    knot, floor = beam - .137, beam - .382
    m.tube('Pan cord', cord, [(pan, 0., beam - .011), (pan, 0., beam - .07), (pan, 0., knot)], .0024, 8)
    m.ellipsoid('Pan knot', cord, (pan, 0., knot), (.0062, .0062, .0070), 12, 8)
    for k in range(3):
        a = tau * k / 3 + .5
        rim = (pan + .099 * cos(a), .099 * sin(a), floor + .001)
        m.tube(f'Pan stay {k}', cord, [(pan, 0., knot), ((pan + rim[0]) / 2., rim[1] / 2., (knot + rim[2]) / 2.), rim], .0014, 6)
        m.ellipsoid(f'Pan stay knot {k}', cord, (rim[0], rim[1], floor - .001), (.0032, .0032, .0032), 8, 6)
    m.lathe('Pan', brass, (pan, 0., floor), [(.004, -.0215), (.045, -.0200), (.078, -.0130), (.098, -.0025), (.1040, .0010), (.1040, .0026),
                                            (.0965, .0004), (.076, -.0105), (.044, -.0170), (.004, -.0185)], 40)
    m.ring('Weight loop', cord, (load, 0., beam - .004), .0118, .0015, 18, 6, rot=(0., pi / 2., 0.))
    m.tube('Weight cord', cord, [(load, 0., beam - .0155), (load, 0., beam - .034), (load, 0., beam - .05)], .0016, 6)
    m.lathe('Weight', 'brass:5C4A2C', (load, 0., beam - .08), [(.018, -.030), (.0235, -.027), (.0265, -.014), (.0245, .002), (.0165, .014),
                                                         (.0085, .020), (.0075, .024), (.0100, .028), (.0085, .033), (.0030, .035)], 24)
    return m.parts, hands.Lathe((0, 0, 0), (0, 0, 1), [(-.06, .0027), (.036, .0027), (.0365, .0068), (.047, .0062)])


def _cloth(size=1., dye='cloth:7C705A'):
    """A cloth folded five times, soft enough to hang a little over the edge of the hand. +Z out of the palm, +X along the fingers."""
    m = _model()
    layers, half, wide, gap, thick = 5, .066 * size, .052 * size, .0046, .0017
    line = []
    for k in range(layers):
        z, way = k * gap, 1 if k % 2 == 0 else -1
        end = half - .0025 * ((k * 7) % 3)                       # No two folds lie quite over each other.
        line += [(way * x * end, z) for x in np.linspace(-1., 1., 15)]
        if k < layers - 1:
            line += [(way * (end + .5 * gap * sin(a)), z + .5 * gap * (1. - cos(a))) for a in np.linspace(0., pi, 7)[1:-1]]
    line = np.array(line)
    along = np.gradient(line, axis=0)
    side = np.stack((-along[:, 1], along[:, 0]), axis=1) / np.maximum(np.linalg.norm(along, axis=1), 1e-9)[:, None]
    outline = np.concatenate((line + side * thick * .5, (line - side * thick * .5)[::-1]))
    deep = (layers - 1) * gap
    rows = []
    for j, t in enumerate(np.linspace(-1., 1., 17)):
        row = []
        for x, z in outline:
            y = t * wide * (1. + .02 * sin(9. * z / gap + 1.))
            over = max(0., abs(x) - .034) / .032, max(0., abs(y) - .030) / .022
            sag = .0085 * over[0] ** 2 + .0060 * over[1] ** 2 + .0006 * sin(70. * x + 55. * y)
            puff = .0016 * (z / deep) * (1. - min(1., (x / half) ** 2)) * (1. - t * t)
            row.append((x, y, z - deep * .5 + puff - sag))
        rows.append(row)
    m.grid('Folded cloth', dye, rows, closed=True, caps=True)
    frame = np.eye(4)
    return m.parts, hands.Box(frame, (.036, .032, deep * .5 + thick * .5))


def _tray(size=1.):
    """A round lacquer tray with one filled cup. The right hand is under its near edge, the middle lies .105 along +X."""
    m = _model()
    mid, dark, glaze = (.105, 0., 0.), 'lacquer:2A1512', 'ceramic:B9B4A2'
    m.lathe('Tray', dark, mid, [(.004, 0.), (.120, 0.), (.137, .0015), (.149, .008), (.1555, .0215), (.1548, .0238), (.1528, .0230),
                                (.1455, .0110), (.134, .0056), (.120, .0044), (.004, .0044)], 56)
    m.ring('Tray rim', 'brass:7A5F34', (mid[0], 0., .0235), .1545, .0011, 56, 6)
    at = (mid[0] + .068, .062, .0044)
    m.lathe('Tea cup', glaze, at, [(.003, .0004), (.0150, .0004), (.0158, .0040), (.0215, .0100), (.0275, .0230), (.0302, .0400), (.0298, .0412),
                                   (.0286, .0404), (.0258, .0236), (.0198, .0118), (.0100, .0072), (.003, .0068)], 28)
    m.lathe('Tea', 'ceramic:5A3418', at, [(.002, .0290), (.0265, .0290), (.0268, .0296), (.002, .0297)], 24)
    return m.parts, hands.Lathe(mid, (0., 0., 1.), [(0., .137), (.008, .149), (.0238, .1556)])


def _chopsticks(size=1.):
    """Long cooking chopsticks, tips down, held a third from the top."""
    m = _model()
    low, top = -.225 * size, .115 * size
    for name, s, slip in (('Upper stick', 1., .0), ('Lower stick', -1., -.006)):
        side = [(s * .0037 * (1. + .9 * k), 0., low + slip + (top - low) * k) for k in (0., .35, .7, 1.)]
        m.tube(name, 'bamboo:8A6B3C', side, (.0021, .0029, .0034, .0036), 10)
        m.tube(name + ' scorch', 'bamboo:2E2216', [(side[0][0], 0., low + slip - .0008), (side[0][0] * 1.06, 0., low + slip + .022)], (.0019, .0026), 10)
    return m.parts, hands.Lathe((0, 0, 0), (0, 0, 1), [(-.1, .0085), (0., .0098), (.1, .0108)])


def _skein(size=1.):
    """A wet hank of silk wrung between two fists, .40 apart along +Z. +X looks down, so it sags and its ends hang that way."""
    m = _model()
    wide, count = .40 * size, 9

    def centre(u):
        if 0. <= u <= wide:
            t = u / wide
            return np.array((.022 * 4. * t * (1. - t), 0., u))
        far, sign = (-u, -1.) if u < 0. else (u - wide, 1.)
        bent = max(0., far - .042)
        return np.array((.95 * bent ** 2 / (bent + .012), 0., (0. if u < 0. else wide) + sign * (min(far, .042) + .42 * bent)))

    for k in range(count):
        end = .108 + .012 * ((k * 5) % 4) / 3.
        points = []
        for u in np.linspace(-end, wide + end, 62):
            inside = np.clip(min(u, wide - u) / .05, 0., 1.)
            loose = np.clip((max(-u, u - wide) - .045) / .07, 0., 1.)
            r = (.0088 - .0012 * inside + .0055 * loose) * (0. if k == 0 else 1.)
            a = tau * k / (count - 1) + tau * 1.9 * np.clip(u, -.045, wide + .045) / wide
            points.append(tuple(centre(u) + np.array((r * cos(a), r * sin(a) * (1. + loose), 0.))))
        # The two ties hold a dense twist. Beyond them the wet fibres divide
        # into unequal, tapering locks. Keep every ring inside the grip intact.
        dye = 'silk:2F3E57' if k % 3 else 'silk:3B4C66'
        radii = np.full(len(points), .0049)
        radii[:5] = (.0011, .0025, .0036, .0041, .0046)
        radii[-5:] = radii[:5][::-1]
        m.tube(f'Silk strand {k}', dye, points, radii, 6)
        for side in (-1, 1):
            path = np.asarray(points[::side])
            for j in range(2):
                angle = k * 2.4 + side * 1.7 + j * pi
                splay = np.array((0., cos(angle), sin(angle)))
                hang = .009 + .006 * sin(3.1 * k + j * 1.9 + side)
                tip = path[-1] + (hang, 0., side * .002)
                lock = [path[-3], path[-2] + .0022 * splay,
                        path[-1] + .003 * splay, tip + .004 * splay]
                m.tube(f'Silk end {k} {side} {j}', dye, lock, (.0014, .0016, .0012, .00042), 5)
    for u, name in ((-.052, 'Near tie'), (wide + .052, 'Far tie')):
        c = centre(u)
        m.ring(name, 'cord:7D7358', tuple(c), .0146, .0014, 18, 5, rot=(0., (-.7 if u < 0. else .7), 0.))
    return m.parts, hands.Lathe((0, 0, 0), (0, 0, 1), [(-.044, .0136), (.044, .0136)])


def _bellcord(size=1.):
    """A plaited cord with a knot and a short tassel. A bell hangs .100 below the grip."""
    m = _model()
    dye, low = 'cord:4E2529', -.100 * size
    for k in range(3):
        m.tube(f'Plait {k}', dye, [(.0021 * cos(tau * (t * 5. + k / 3.)), .0021 * sin(tau * (t * 5. + k / 3.)), .030 + (low - .030) * t)
                                   for t in np.linspace(0., 1., 34)], .0019, 6)
    m.ellipsoid('Knot', dye, (0., 0., .036), (.0070, .0070, .0064), 12, 8)
    for k in range(7):
        a = tau * k / 7.
        m.tube(f'Tassel {k}', dye, [(.003 * cos(a), .003 * sin(a), .040), (.0085 * cos(a), .0085 * sin(a), .052),
                                    (.0150 * cos(a), .0150 * sin(a), .047), (.0165 * cos(a), .0165 * sin(a), .030 - .003 * (k % 3))], .0013, 5)
    m.ring('Cord loop', dye, (0., 0., low - .006), .0075, .0020, 16, 6, rot=(pi / 2., 0., 0.))
    return m.parts, hands.Lathe((0, 0, 0), (0, 0, 1), [(low, .0038), (.030, .0038), (.036, .0070)])


def _thread(size=1.):
    """Weft drawn off a shuttle: two plies, .200 long, from its eye upwards. Stands "on" the shuttle."""
    m = _model()
    for k in range(2):
        m.tube(f'Weft ply {k}', 'cord:C9B48A', [(.00045 * cos(tau * (t * 24. + k / 2.)), .00045 * sin(tau * (t * 24. + k / 2.)), .200 * size * t)
                                                 for t in np.linspace(0., 1., 97)], .00055, 5)
    return m.parts, hands.Lathe((0, 0, 0), (0, 0, 1), [(0., .001), (.200 * size, .001)])


MAKERS = {'thread': _thread, 'bellcord': _bellcord, 'tray': _tray, 'chopsticks': _chopsticks, 'skein': _skein, 'cloth': _cloth, 'brush': _brush, 'drill': _drill, 'tally': _tally, 'steelyard': _steelyard}


# ---------------------------------------------------------------- from pose.json to the hand

def move(v, found, row):
    """New places for the points of a hung thing: {"axis": {"island", "ring", "flip"}, "point": 11, "to": {...}}."""
    _, way = axis_of(v[found[row['axis']['island']]], row['axis'].get('ring'), row['axis'].get('flat'))
    way = -way if row['axis'].get('flip') else way
    old, to = frame(way, row.get('front', (0., -1., 0.))), row['to']
    turned = frame(to['axis'], to.get('front', (0., -1., 0.))) @ old.T
    index = np.unique(np.concatenate(list(found.values())))
    return index, (v[index] - v[found[row['point']]].mean(axis=0)) @ turned.T + np.asarray(to['at'], dtype='d')


def hang(ctx):
    """Move gear that stays on the body to a new place, once per build. Costume may call it first, to tie straps to it.

    "hung": {"jian": {"islands": [...], "axis": {"island": 0}, "point": 11, "bone": "pelvis",
                      "to": {"at": [x, y, z], "axis": [x, y, z], "front": [x, y, z]}}}
    `point` is the island whose centre goes to `at`. `front` turns the thing about its axis. "carry": "lowerarm_l" hands it to
    an arm once the stance is found, see carry().
    """
    done = ctx.notes.setdefault('hung', [])
    for name, row in ctx.settings('pose').get('hung', {}).items():
        if name in done or ctx.gear is None:
            continue
        found, v = find(ctx, row['islands']), core.vertices(ctx.gear)
        index, v[index] = move(v, found, row)
        ctx.gear.data.vertices.foreach_set('co', v.astype('f').ravel())
        ctx.gear.data.update()
        bind_rigid(ctx.gear, index, row['bone'])
        done.append(name)
        print('HUNG', f'{ctx.p.i:02d}', name, len(found), 'pieces')


def carried(points, a, b):
    """Points of the bind pose that joint matrix b brings to where matrix a brought them."""
    m = np.linalg.inv(b) @ a
    return points @ m[:3, :3].T + m[:3, 3]


def carry(ctx, rig, spec):
    """Give a hung thing to the arm that carries it, such as a basket in the bend of an arm. It hangs in its place first, so
    that the hand finds it there. The stance does not change, but from now on it goes where the arm goes."""
    for name, row in spec.get('hung', {}).items():
        if not row.get('carry') or ctx.gear is None:
            continue
        found, v, w = find(ctx, row['islands']), core.vertices(ctx.gear), rig.world()
        index = np.concatenate(list(found.values()))
        v[index] = carried(v[index], w[rig.ids[row['bone']]], w[rig.ids[row['carry']]])
        ctx.gear.data.vertices.foreach_set('co', v.astype('f').ravel())
        ctx.gear.data.update()
        bind_rigid(ctx.gear, index, row['carry'])
        print('CARRY', f'{ctx.p.i:02d}', name, len(found), 'pieces go with', row['carry'])


def collect(ctx, rig, spec):
    """Every prop with its points and touch field in its own space, origin at the grip."""
    hang(ctx)
    out = {}
    rows = {**spec.get('props', {}), **ctx.notes.get('hold', {})}
    arms = spec.get('arms', {})
    gone = [i for part in find(ctx, spec['clear']).values() for i in part] if spec.get('clear') and ctx.gear else []
    ctx.notes['clear'] = gone
    for name, row in rows.items():
        prop = {'kg': .3, **row, 'name': name}
        if 'islands' in row:
            found = find(ctx, row['islands'])
            if len(found) < .6 * len(row['islands']):
                print(f'PROP {name} is no longer in the Equipment of {ctx.p.i:02d}')
                continue
            index = np.unique(np.concatenate(list(found.values())))
            lead = row['axis'].get('islands') or [row['axis']['island']]
            source = np.concatenate([found[k] for k in lead if k in found])
            prop['object'], prop['index'] = ctx.gear, index
            at, way = axis_of(core.vertices(ctx.gear)[source], row['axis'].get('ring'), row['axis'].get('flat'))
        else:
            piece = row.get('object') or ctx.notes.get('pieces', {}).get(row.get('piece'))
            if piece is None:
                parts, prop['field'] = MAKERS[row['piece']](row.get('size', 1.))
                prop['parts'] = parts
                prop['low'] = min(v[2] for part in parts for v in part.verts)
                out[name] = prop
                continue
            obj, index = piece if isinstance(piece, tuple) else (piece, np.arange(len(piece.data.vertices)))
            prop['object'], prop['index'] = obj, np.asarray(index)
            at, way = axis_of(core.vertices(obj)[prop['index']], row.get('axis', {}).get('ring'))
        if row.get('axis', {}).get('flip'):
            way = -way
        front = np.asarray(row.get('front', (0., -1., 0.)), dtype='d')
        base = np.eye(4)
        base[:3, 2] = way
        base[:3, 0] = unit(front - way * (front @ way))
        base[:3, 1] = np.cross(base[:3, 2], base[:3, 0])
        base[:3, 3] = at
        local, tri = of_mesh(prop['object'], prop['index'], base, row)
        if 'held' in row:                          # Only this part goes into the hand, such as the bail of a lantern.
            mine = np.isin(prop['index'], np.concatenate([found[k] for k in row['held'] if k in found]))
            tri = tri[mine[tri].all(axis=1)]
        else:
            mine = np.ones(len(local), dtype=bool)
        touched = local[mine, 2]
        grip = row.get('grip_at', 0. if 'on' in row else .5 * (touched.max() + (touched.min() if 'held' in row else 0.)))
        if row.get('planted'):
            goal = arms[row['hand']]
            grip = goal['at'][2] / unit(goal['axis'])[2]
        local[:, 2] -= grip
        prop['points'], prop['grip_at'], prop['low'] = local, float(grip), float(local[:, 2].min())
        prop['tri'] = tri
        reach = row.get('reach', .14)
        rows_ = profile(local, tri, max(local[mine, 2].min(), -reach), min(local[mine, 2].max(), reach))
        prop['field'] = hands.Lathe((0, 0, 0), (0, 0, 1), rows_)
        if row.get('real'):                        # A flat handle. As a round thing it would be as thick as its widest side.
            prop['field'] = hands.Shape(local, tri[(abs(local[tri, 2]) < reach + .04).any(axis=1)])
        out[name] = prop
    return out


def bind_rigid(obj, index, joint):
    """Hand every listed vertex to one joint."""
    group = obj.vertex_groups.get(joint) or obj.vertex_groups.new(name=joint)
    index = [int(i) for i in index]
    for g in obj.vertex_groups:
        g.remove(index)
    group.add(index, 1., 'REPLACE')


def mark(obj, index, hand):
    """Point attribute `Held`: 1 for a prop in the left hand, 2 in the right, 0 for everything else."""
    layer = obj.data.attributes.get('Held') or obj.data.attributes.new('Held', 'INT', 'POINT')
    values = np.zeros(len(obj.data.vertices), 'i')
    layer.data.foreach_get('value', values)
    values[np.asarray(index)] = 1 + (hand == 'r')
    layer.data.foreach_set('value', values)


def place(ctx, rig, held):
    """Write the props into the bind mesh on their hand joints."""
    import bpy
    for prop in held.values():
        m, joint = prop['frame'], 'hand_' + prop['hand']
        if 'parts' in prop:
            obj = build(ctx, prop, m)
            bind_rigid(obj, range(len(obj.data.vertices)), joint)
            mark(obj, range(len(obj.data.vertices)), prop['hand'])
            prop['object'] = obj
        else:
            obj = prop['object']
            v = core.vertices(obj)
            v[prop['index']] = prop['points'] @ m[:3, :3].T + m[:3, 3]
            obj.data.vertices.foreach_set('co', v.ravel())
            bind_rigid(obj, prop['index'], joint)
            mark(obj, prop['index'], prop['hand'])
            obj.data.update()
    if ctx.notes.get('clear'):
        import bmesh
        find(ctx, ())                       # the numbers must be those of the mesh as it is now
        before = core.vertices(ctx.gear)
        kept = np.ones(len(before), bool)
        kept[np.array(ctx.notes['clear'], int)] = False
        bm = bmesh.new()
        bm.from_mesh(ctx.gear.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in ctx.notes['clear']], context='VERTS')
        bm.to_mesh(ctx.gear.data)
        bm.free()
        ctx.gear.data.update()
        if not np.allclose(core.vertices(ctx.gear), before[kept], atol=1e-6):
            raise ValueError('Deleting gear has changed the order of its points')
        # All later points moved up. Without this, seat_again would look for a piece where another one lies.
        moved = np.cumsum(kept) - 1
        ctx.notes['islands'] = {k: moved[rows[kept[rows]]] for k, rows in ctx.notes['islands'].items() if kept[rows].any()}
        for prop in held.values():
            if prop.get('object') is ctx.gear:
                prop['index'] = moved[np.asarray(prop['index'], int)]
        ctx.notes['clear'] = []
    fresh = [p['object'] for p in held.values() if 'parts' in p]
    if fresh:
        join(ctx, fresh)
    if 'islands' in ctx.notes and ctx.gear is not None:
        ctx.notes['gear_points'] = len(ctx.gear.data.vertices)          # new props lie behind the old points
    bpy.context.view_layer.update()


def build(ctx, prop, m):
    """A new prop as a mesh in bind space with the shared slots, dye and detail coordinates."""
    import bpy
    import studio
    obj = studio.mesh_object(ctx.name('Prop_' + prop['name']), prop['parts'], ctx.p, ctx.collection)
    mesh = obj.data
    v = core.vertices(obj)
    mesh.vertices.foreach_set('co', (v @ m[:3, :3].T + m[:3, 3]).ravel())
    scales = {name: scale for name, scale in studio.FAMILY.values()}
    uv = np.empty(2 * len(mesh.loops), dtype='f')
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    uv = uv.reshape(-1, 2)
    slots = np.empty(len(mesh.polygons), dtype='i')
    mesh.polygons.foreach_get('material_index', slots)
    starts = np.empty(len(mesh.polygons), dtype='i')
    totals = np.empty(len(mesh.polygons), dtype='i')
    mesh.polygons.foreach_get('loop_start', starts)
    mesh.polygons.foreach_get('loop_total', totals)
    family = [s.name.removeprefix('M_SJ_') for s in mesh.materials]
    scale = np.repeat(np.array([scales[f] for f in family])[slots], totals)
    if ctx.gear is None or 'Detail' in ctx.gear.data.uv_layers:
        # One unit of Detail is ten centimetres of cloth.
        mesh.uv_layers.new(name='Detail').uv.foreach_set('vector', (uv * scale[:, None] / .1).astype('f').ravel())
        mesh.uv_layers.active = mesh.uv_layers['UVMap']
    dress(ctx, mesh, prop['parts'], starts, slots)
    mesh.update()
    return ctx.link(obj)


def dress(ctx, mesh, parts, starts, slots):
    """Shared slots by the stuff of each part, and light wear in the alpha of the dye."""
    if not core.owns('surface'):
        return
    import surface
    names = [SLOT[ctx.p.palette.get(part.mat, part.mat).split(':')[0]] for part in parts]
    used = list(dict.fromkeys(names))
    first = np.empty(len(mesh.loops), dtype='i')
    mesh.loops.foreach_get('vertex_index', first)
    owner = np.repeat(np.arange(len(parts)), [len(part.verts) for part in parts])[first[starts]]
    mesh.materials.clear()
    for name in used:
        mesh.materials.append(surface.shared(name))
    slots[:] = np.array([used.index(n) for n in names])[owner]
    mesh.polygons.foreach_set('material_index', slots)
    dye = np.empty(4 * len(mesh.vertices), dtype='f')
    mesh.color_attributes['Dye'].data.foreach_get('color', dye)
    dye[3::4] = WEAR
    mesh.color_attributes['Dye'].data.foreach_set('color', dye)


def join(ctx, objects):
    """Add new props to the Equipment."""
    import bpy
    if ctx.gear is None:
        ctx.gear = objects[0]
        ctx.gear.name = ctx.gear.data.name = ctx.name('Equipment')
        objects = objects[1:]
    if objects:
        with bpy.context.temp_override(active_object=ctx.gear, object=ctx.gear,
                                       selected_objects=[ctx.gear, *objects],
                                       selected_editable_objects=[ctx.gear, *objects]):
            bpy.ops.object.join()
        for g in list(ctx.gear.vertex_groups):
            if g.name not in ctx.arm.data.bones:
                ctx.gear.vertex_groups.remove(g)
