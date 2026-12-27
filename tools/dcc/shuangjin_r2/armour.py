"""Lamellar and scale armour from separate plates, laid in rows on a fitted backing.

Every plate is its own small solid with a bevelled edge. It is bound to one mix
of joints, so it never bends. Rows overlap like shingles and cords cross every
seam. The attribute Role keeps the place of each point in its plate for the
detail levels, see thin().
"""
import numpy as np

import garment as g

RIM = 10                      # points around one plate
KEEL = 3 * RIM                # upper end of the ridge down the middle, the lower end follows
PLATE = KEEL + 2              # back rim, outer rim, face rim, ridge
TOP = (0, 1, 2)               # sides of the outline that the row above covers


def outline(wide, tall, point=0.):
    """Ten points anticlockwise from the lower right, seen from outside. `point` drops the middle."""
    a, b, r = wide / 2., tall / 2., min(wide, tall) * .17
    return np.array([(a, b - r), (a - r, b), (-a + r, b), (-a, b - r), (-a, -b + r), (-a + .35 * r, -b + .35 * r),
                     (-a + r, -b), (a - r, -b), (a - .35 * r, -b + .35 * r), (a, -b + r)]) \
        - [0., point] * (np.array([0, 0, 0, 0, 0, .3, 1, 1, .3, 0])[:, None])


def plate(wide, tall, thick, bend, point=0., bevel=.0013, keel=.0017):
    """Points and faces of one plate, hammered to a soft ridge down its middle. x across, y up, z out.

    Triangles have -1 as their fourth corner.
    """
    o = outline(wide, tall, point)
    small = o * (1. - 2. * bevel / np.array([wide, tall]))
    v = np.concatenate((np.c_[o, np.zeros(RIM)], np.c_[o, np.full(RIM, thick - bevel * .7)],
                        np.c_[small, np.full(RIM, thick)],
                        [(0., tall * .34, thick + keel), (0., -tall * .33 - point, thick + keel)]))
    v[:, 2] -= bend * v[:, 0] ** 2 / 2.
    k = np.arange(RIM)
    j = (k + 1) % RIM
    side = np.stack((k, j, RIM + j, RIM + k), axis=1)
    side = np.delete(side, TOP, axis=0)
    bevels = np.stack((RIM + k, RIM + j, 2 * RIM + j, 2 * RIM + k), axis=1)
    c, a, b = 2 * RIM, KEEL, KEEL + 1
    cap = np.array([(c, c + 1, c + 2, a), (c + 2, c + 3, a, -1), (c + 3, c + 4, b, a), (c + 4, c + 5, c + 6, b),
                    (c + 6, c + 7, b, -1), (c + 7, c + 8, c + 9, b), (c + 9, c, a, b)])
    return v, np.concatenate((side, bevels, cap))


def dash(a, b, wide, high):
    """A lacing cord pulled flat over a plate from a to b, with its height at every station. Local x, y, z."""
    a, b = np.asarray(a, 'd'), np.asarray(b, 'd')
    along = (b - a) / np.linalg.norm(b - a)
    across = np.array([-along[1], along[0]]) * wide / 2.
    v = []
    for t, z in zip(np.linspace(0., 1., len(high)), high):
        q = a + (b - a) * t
        v += [(*(q - across), z - wide * .4), (*q, z), (*(q + across), z - wide * .4)]
    k = np.array([(0, 3, 4, 1), (1, 4, 5, 2)])
    return np.array(v), np.concatenate([k + 3 * n for n in range(len(high) - 1)])


def lay(bed, pitch, tall, start, rows, fan, inset, seed, jitter=.5):
    """Plate seats: middle u, top v, pitch across, row and column."""
    rng = np.random.default_rng(seed)
    out = []
    for r in range(rows):
        v = start + r * pitch[1]
        lo, hi = bed.span(v + tall * .5)
        lo, hi = lo + inset, hi - inset
        if fan:
            lo0, hi0 = bed.span(start + rows * pitch[1] * .5)
            n = max(int(round((hi0 - lo0 - 2 * inset) / pitch[0])), 1)
        else:
            n = max(int((hi - lo) / pitch[0]), 1)
        gap = (hi - lo) / n
        for c in range(n):
            out.append((lo + (c + .5) * gap, v + jitter * .0012 * rng.normal(), gap, r, c))
    return np.array(out)


def rows_on(bed, name, pitch=(.035, .046), size=(.038, .062), thick=.0018, start=.008, end=.003, rows=None, fan=False,
            inset=.006, bend=4., lift=(.0026, .0086), colour='4A4C50', tile='Iron', lace='2A211D', rust='4A3328',
            seed=1, point=0., weigh=None, uneven=1.):
    """Lay rows of laced plates on a bed. Returns the plates, their cords and the holes.

    lift: how far the upper and the lower end of a plate stand off the bed. uneven: how
    much plates differ in tilt, gap, height and tone.
    """
    wide, tall = size
    # Rows share the depth evenly, so that the last plates end on the lower edge.
    depth = bed.v[-1] - start - tall - end
    if rows is None:
        rows = max(int(round(depth / pitch[1])), 1) + 1
    pitch = pitch[0], depth / max(rows - 1, 1)
    seat = lay(bed, pitch, tall, start, rows, fan, inset, seed)
    rng = np.random.default_rng(seed + 100)
    u, v, gap, row, col = seat.T
    # Plates follow the cut of the board, so rows on a widening board fan out and do not lean.
    span = lambda depth: np.maximum(np.subtract(*bed.span(depth)[::-1]), 1e-6)
    along = lambda depth: u * span(depth) / span(v + tall * .5)
    top, n0 = bed.at(along(v), v)
    low, n1 = bed.at(along(v + tall), v + tall)
    left, _ = bed.at(u - .3 * wide, v + tall * .5)
    right, _ = bed.at(u + .3 * wide, v + tall * .5)
    # Every plate rests one edge on its neighbour and sits a little differently.
    lean, roll, nod, stand = (rng.normal(size=len(u)).clip(-2., 2.) * k * uneven for k in (.030, .020, .0013, .0004))
    lean = lean + .055
    top, low = top + n0 * (lift[0] + stand)[:, None], low + n1 * (lift[1] + stand + nod)[:, None]
    # Where the board bulges, the row below would come out over this one. The plate rises until it clears that row.
    part, need = pitch[1] / tall, np.zeros(len(u))
    for f in np.linspace(part, 1., 5):
        under, out = bed.at(along(v + tall * f), v + tall * f)
        high = lift[0] + (f - part) * (lift[1] - lift[0]) + thick + .0030
        need = np.maximum(need, (g.dot(under - g.lerp(top, low, f), out) + high) / f)
    low = low + n1 * np.where(row < rows - 1, np.clip(need, 0., .014), 0.)[:, None]
    Y = g.unit(top - low)
    X = right - left
    X = g.unit(X - Y * g.dot(X, Y)[:, None])
    N = np.cross(X, Y)
    away = g.dot(N, n0) < 0.
    X[away], N[away] = -X[away], -N[away]
    X, N = X * np.cos(lean)[:, None] + N * np.sin(lean)[:, None], N * np.cos(lean)[:, None] - X * np.sin(lean)[:, None]
    X, Y = X * np.cos(roll)[:, None] + Y * np.sin(roll)[:, None], Y * np.cos(roll)[:, None] - X * np.sin(roll)[:, None]
    centre = (top + low) / 2. + X * (.0007 * uneven * rng.normal(size=len(u)))[:, None]
    w = bed.take(bed.w, u, v + tall * .4) if weigh is None else weigh(centre)
    w = np.asarray(w)

    def place(shape, scale=None):
        q = np.repeat(shape[None], len(u), axis=0)
        if scale is not None:
            q[..., 0] *= scale[:, None]
        return centre[:, None] + q[..., :1] * X[:, None] + q[..., 1:2] * Y[:, None] + q[..., 2:] * N[:, None]

    stretch = (gap + size[0] - pitch[0]) / wide * (1. - .05 * uneven * rng.random(len(u)))
    shape, faces = plate(wide, tall, thick, bend, point)
    p = place(shape, stretch)
    count = len(u)
    flat = np.where(faces[None] < 0, -1, faces[None] + np.arange(count)[:, None, None] * PLATE).reshape(-1, 4)
    seatuv = shape[:, :2] * [1., -1.] + np.stack((u, v), axis=1)[:, None] + rng.uniform(0., .3, (count, 1, 2))
    base = g.paint(p.reshape(-1, 3), colour, seed, mottle=.07)
    tone = np.repeat(np.exp(.20 * uneven * rng.normal(size=count).clip(-2., 2.)), PLATE)
    old = np.repeat(np.clip(rng.normal(-.35, .45, count), 0., .7) * uneven, PLATE)
    # Dirt gathers low on a plate. Its upper part and the edge under its neighbour lie in shadow.
    x, y = shape[:, 0] / wide + .5, shape[:, 1] / tall + .5
    grime = np.tile(.16 * g.step(.4, .0, y), count)
    shade = np.tile(g.lerp(.30, 1., g.step(1.02, .42, y)) * g.lerp(.72, 1., g.step(.0, .30, x)), count)
    base[:, :3] = g.lerp(base[:, :3] * tone[:, None], g.linear(rust)[None], (old * .55 + grime)[:, None]) * shade[:, None]
    worn = np.r_[np.full(RIM, .3), np.full(RIM, .62), np.full(RIM, .08), .16, .22]
    base[:, 3] = np.clip(np.tile(worn, count) * np.repeat(.45 + .65 * rng.random(count), PLATE), 0., 1.)
    plates = g.Piece(name, tile, p.reshape(-1, 3), flat, seatuv.reshape(-1, 2)[flat], np.clip(base, 0., 1.),
                     np.repeat(w, PLATE, axis=0), kind='plate', smooth=False)
    out = [plates]

    # Cords, pulled tight: two that carry the plate from under the row above, and one over each seam.
    shown = pitch[1]
    y0 = -tall / 2.
    half = wide / 2.
    ridge = lambda x: .0017 * (1. - abs(x) / half)
    cords = [(dash((x, y0 + shown * 1.12), (x, y0 + shown * .70), .0034, np.array([.0014, -.0004]) + ridge(x)), np.ones(count, bool))
             for x in (-.0036, .0036)]
    has_next = np.zeros(count, bool)
    has_next[:-1] = row[1:] == row[:-1]
    cords.append((dash((half - .0080, y0 + shown * .54), (half + .0036, y0 + shown * .43), .0032, (-.0004, .0013, -.0036)), has_next))
    pv, pf, pw, puv, at = [], [], [], [], 0
    for (shape, f), use in cords:
        q = shape.copy()
        q[:, 2] += thick - bend * q[:, 0] ** 2 / 2. + .0002
        q = place(q)[use]
        size = len(shape)
        pv.append(q.reshape(-1, 3))
        pf.append((f[None] + np.arange(use.sum())[:, None, None] * size).reshape(-1, 4) + at)
        pw.append(np.repeat(w[use], size, axis=0))
        puv.append(np.tile([(x * .0017, y * .006) for y in range(size // 3) for x in range(3)], (use.sum(), 1)))
        at += use.sum() * size
    pv, pf, uv = np.concatenate(pv), np.concatenate(pf), np.concatenate(puv)
    out.append(g.Piece(name + ' lacing', 'Rope', pv, pf, uv[pf], g.paint(pv, lace, seed + 1, wear=.15),
                       np.concatenate(pw), kind='lace'))

    # The punched holes that the cords go through, as small dark lozenges.
    s = .0017
    spots = [(x, y0 + shown * .67) for x in (-.0036, .0036)]
    quad = np.concatenate([np.array([(x, y - s, 0.), (x + s, y, 0.), (x, y + s, 0.), (x - s, y, 0.)]) for x, y in spots])
    quad[:, 2] = thick + .0004 + ridge(quad[:, 0]) - bend * quad[:, 0] ** 2 / 2.
    hv = place(quad).reshape(-1, 3)
    hf = np.arange(len(hv)).reshape(-1, 4)
    out.append(g.Piece(name + ' holes', 'Leather', hv, hf, np.zeros((len(hf), 4, 2)), g.paint(hv, '0C0B0B', 0),
                       np.repeat(w, len(quad), axis=0), kind='hole', smooth=False))
    return out


def binding(bed, name, colour='35291F', tile='Leather', wide=.011, high=.0042, sides=('top', 'left', 'low', 'right'),
            spacing=.02, off=.003, seed=5, stitch=None):
    """A folded hide edge round a bed. `sides` picks which edges get one."""
    rows, cols = bed.p.shape[:2]
    edge = {'top': [(0, c) for c in range(cols)], 'right': [(r, cols - 1) for r in range(rows)],
            'low': [(rows - 1, c) for c in range(cols - 1, -1, -1)], 'left': [(r, 0) for r in range(rows - 1, -1, -1)]}
    order = [k for k in ('top', 'right', 'low', 'left') if k in sides]
    ring = len(order) == 4
    runs = [sum((edge[k][1 if n and order[n - 1] != k else 0:] for n, k in enumerate(order)), [])] if ring \
        else [edge[k] for k in order]
    out = []
    for n, run in enumerate(runs):
        ids = np.array(run)
        p = bed.p[ids[:, 0], ids[:, 1]] + bed.n[ids[:, 0], ids[:, 1]] * off
        w = bed.w[ids[:, 0], ids[:, 1]]
        s = g.lengths(p)
        k = max(int(s[-1] / spacing), 4)
        at = np.linspace(0., s[-1], k + 1)
        if ring:
            at = at[:-1]
        take = lambda a: np.stack([np.interp(at, s, a[:, c]) for c in range(a.shape[1])], axis=1)
        path, normal, w = take(p), g.unit(take(bed.n[ids[:, 0], ids[:, 1]])), take(w)
        flat = lambda x: 1. / np.sqrt((np.cos(x) / (high / wide)) ** 2 + np.sin(x) ** 2)
        piece = g.tube(name if ring else f'{name} {order[n]}', tile, path, wide, colour, 6, closed=ring,
                       profile=flat, face=normal, seed=seed + n, wear=.55, kind='trim')
        piece.w = np.repeat(w, 6, axis=0)
        if not ring:
            piece.w = np.concatenate((piece.w, w[:1], w[-1:]))
        out.append(piece)
    return out


def thin(level):
    """Which point of a plate every one of its points moves to. Level 1 drops the bevel, level 2 keeps the bare face."""
    keep = np.arange(PLATE)
    keep[RIM:2 * RIM] = keep[2 * RIM:KEEL]
    if level > 1:
        corner = np.array([0, 0, 3, 3, 4, 4, 4, 9, 9, 9])
        for ring in range(3):
            keep[ring * RIM:(ring + 1) * RIM] = 2 * RIM + corner
        keep[KEEL:] = 2 * RIM + 3, 2 * RIM + 4
    return keep
