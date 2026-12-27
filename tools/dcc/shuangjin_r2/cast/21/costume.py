"""The florist's jacket hangs straight from her shoulder blades to the sash. A step only she needs."""
import numpy as np

import garment as g


def straight_back(w, low, blades, slack=.014, off=0.):
    """Let the next clothes hang straight from the shoulder blades to the sash. Call it between hair_off and hair_on.

    low: height of the sash, blades: height of the shoulder blades. slack: how far the cloth stands off at the sash.
    off: how far it stands off the back between the two, so that neither ribs nor blades show through it.
    """
    b = w.body
    v, c = b.v.copy(), w.spine(b.v[:, 2])
    back = (v[:, 1] > c[:, 1] + .02) & (b.arm < .45) & (v[:, 2] > low - .03) & (v[:, 2] < blades + .03)
    x, z = np.linspace(-.17, .17, 35), np.linspace(low - .02, blades + .02, 24)
    deep = np.full((len(z), len(x)), -1.)
    i, j = (np.clip(np.rint((q - g_[0]) / (g_[1] - g_[0])).astype(int), 0, len(g_) - 1) for q, g_ in ((v[back, 2], z), (v[back, 0], x)))
    np.maximum.at(deep, (i, j), v[back, 1])
    full = deep > -1.
    for row, seen in zip(deep, full):
        row[~seen] = np.interp(x[~seen], x[seen], row[seen]) if seen.any() else c[:, 1].mean()

    def bridge(line, at):
        """The upper hull of a line: a string laid over its hills."""
        keep = []
        for k in range(len(at)):
            while len(keep) > 1 and (line[keep[-1]] - line[keep[-2]]) * (at[k] - at[keep[-1]]) <= (line[k] - line[keep[-1]]) * (at[keep[-1]] - at[keep[-2]]):
                keep.pop()
            keep.append(k)
        return np.interp(at, at[keep], line[keep])

    goal = deep + slack * g.step(blades, low, z)[:, None] * g.step(.17, .10, np.abs(x))[None]
    goal = np.array([bridge(row, x) for row in goal])
    goal = np.array([bridge(col, z) for col in goal.T]).T
    goal = goal + off * (g.step(low, low + .05, z) * g.step(blades + .03, blades - .04, z))[:, None]
    push = (goal - deep) * g.step(.17, .12, np.abs(x))[None]
    fz, fx = np.interp(v[:, 2], z, np.arange(len(z))), np.interp(v[:, 0], x, np.arange(len(x)))
    i, j = np.minimum(fz.astype(int), len(z) - 2), np.minimum(fx.astype(int), len(x) - 2)
    a, d = fz - i, fx - j
    more = (push[i, j] * (1 - d) + push[i, j + 1] * d) * (1 - a) + (push[i + 1, j] * (1 - d) + push[i + 1, j + 1] * d) * a
    fade = g.step(low - .05, low - .01, v[:, 2]) * g.step(blades + .06, blades, v[:, 2]) * g.step(.01, .05, v[:, 1] - c[:, 1]) * g.step(.5, .25, b.arm)
    v[:, 1] += more * fade
    b.v = v
    b.trees.clear()
    print(f'BACK hangs up to {(more * fade).max() * 1000:.0f} mm off the hollow', flush=True)


def flatten(w, at, radius=.022, passes=90):
    """Smooth a scrap of sculpted cloth down to the skin round it. at: its place, radius: metres that the smoothing reaches."""
    b = w.body
    v = b.v.copy()
    k = g.step(radius, .55 * radius, np.linalg.norm(v - np.asarray(at, 'd'), axis=1))[:, None]
    e = g.edges_of(b.tri)
    e = e[(k[e] > 0.).any(axis=1)[:, 0]]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    for _ in range(passes):
        mean = np.stack([np.bincount(e[:, 0], v[e[:, 1], j], len(v)) + np.bincount(e[:, 1], v[e[:, 0], j], len(v)) for j in range(3)], axis=1) / count
        v += .5 * k * (mean - v)
    print(f'FLATTEN {np.round(at, 2).tolist()}: {int((k > 0.).sum())} points, moved by at most {1000. * np.linalg.norm(v - b.v, axis=1).max():.0f} mm', flush=True)
    b.reshape(v)


def raise_hem(w, name, much, start=70., full=140.):
    """Lift the hem of a skirt behind, evenly on both sides, so that a lifted heel stays free.

    much: metres at the back. It begins `start` degrees from the front and is whole at `full`. level_hem() measures the cloth
    instead, and made one side of these pleats 5 cm higher than the other.
    """
    b, base = w.body, next(q for q in w.pieces if q.name == name)
    rows, cols, _ = base.notes['ring']
    grid = base.near[:rows * cols].reshape(rows, cols, 3)
    c, top, low = np.median(grid[0, :, :2], axis=0), grid[0, :, 2].mean(), grid[-1, :, 2].mean()

    def lift(p):
        a = abs(np.degrees(np.arctan2(p[:, 0] - c[0], c[1] - p[:, 1])))
        return np.c_[np.zeros((len(p), 2)), much * g.step(start, full, a) * np.clip((top - p[:, 2]) / (top - low), 0., 1.1)]

    flat = grid.reshape(-1, 3).copy()
    b.layers = [(q[0] + lift(q[0]), *q[1:]) if len(q[0]) == len(flat) and abs(q[0] - flat).max() < 1e-4 else q for q in b.layers]
    b.trees.clear()
    for piece in w.pieces:
        if piece.name == name or piece.name.startswith(name + ' '):
            move = lift(piece.near if piece.near is not None else piece.v)
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
    print(f'RAISE HEM {name}: {1000. * much:.0f} mm behind', flush=True)


def hug(w, name, leg, gap, reach=.05, whole=False):
    """Draw the upper end of a wrap in to the trouser leg inside it, all the way round, and out where the leg comes through.

    gap: from the leg to the middle of the cloth. reach: how far down this fades out, whole: not at all.
    """
    b, inside = w.body, next(q for q in w.pieces if q.name == leg)
    ids = np.asarray(inside.faces)
    skin = g.Skin(inside.v, np.concatenate((ids[:, :3], ids[ids[:, 3] >= 0][:, [0, 2, 3]])))
    base = next(q for q in w.pieces if q.name == name)
    top, most = base.near[:, 2].max(), 0.
    for piece in w.pieces:
        if piece.name != name and piece.name != name + ' cord':
            continue
        p = piece.near if piece.near is not None else piece.v
        k = np.ones(len(p)) if whole else g.step(top - reach, top - .25 * reach, p[:, 2])
        rows = np.flatnonzero(k > 0.)
        if not len(rows):
            continue
        around = inside.v[abs(inside.v[:, 2] - top + .02) < .03]
        c = np.r_[(around[:, :2].min(axis=0) + around[:, :2].max(axis=0)) / 2., 0.]
        off = (p[rows] - c) * [1., 1., 0.]
        r = np.linalg.norm(off, axis=1)
        way = off / r[:, None]
        hit, _ = skin.ray(c + p[rows] * [0., 0., 1.] + way * .2, -way, .2)
        far = np.linalg.norm((hit - c) * [1., 1., 0.], axis=1) + gap + (.0035 if piece.name != name else 0.)
        move = np.where(np.isfinite(far), far - r, 0.) * k[rows]
        most = max(most, abs(move).max())
        piece.v[rows] += way * move[:, None]
        if piece.near is not None and piece.near is not piece.v:
            piece.near[rows] += way * move[:, None]
    print(f'HUG {name}: by at most {1000. * most:.0f} mm', flush=True)


def slim_inside(w, low, high, much=.004, soft=.012):
    """Draw what the ankle wraps hide, trouser ends and skin, in between these heights. In a long stride specks came through."""
    b, v = w.body, w.body.v.copy()
    k = lambda z: much * g.step(low, low + soft, z) * g.step(high, high - soft, z)
    for tail in ('_l', '_r'):
        piece = next(q for q in w.pieces if q.name == 'Trouser leg' + tail)
        shin = np.flatnonzero((b.share('thigh', 'calf', 'foot', tail=tail) > .5) & (v[:, 2] > low - .01) & (v[:, 2] < high + .01))
        at = np.arange(low, high + .004, .008)
        rows = [v[shin][abs(v[shin, 2] - z) < .009, :2] for z in at]
        rows = [q if len(q) > 5 else piece.near[abs(piece.near[:, 2] - z) < .012, :2] for q, z in zip(rows, at)]
        middle = np.array([(q.min(axis=0) + q.max(axis=0)) / 2. if len(q) > 5 else [np.nan] * 2 for q in rows])
        good = np.isfinite(middle[:, 0])

        def inward(p):
            off = p[:, :2] - np.stack([np.interp(p[:, 2], at[good], middle[good, j]) for j in (0, 1)], axis=1)
            return np.c_[-off / np.maximum(np.linalg.norm(off, axis=1), 1e-6)[:, None] * k(p[:, 2])[:, None], np.zeros(len(p))]

        v[shin] += inward(v[shin])
        move = inward(piece.near)
        piece.v, piece.near = piece.v + move, piece.near + move
    print(f'SLIM INSIDE by {1000. * much:.0f} mm between {low} and {high}: {int((np.linalg.norm(v - b.v, axis=1) > .0005).sum())} points of the body', flush=True)
    b.reshape(v)


def hide_rim(w, on, box, reach=.022, deep=.004, far=.03, strip=None):
    """Let the open edge of sculpted hair end inside the clothes it lies on. It stood off them, and from the side one saw the cut.

    on: names of the garments below it. box: [[left, right], [front, back], [low, high]], bind pose, where the edge runs. reach: how much
    of the hair beside the edge bends in with it. deep: metres below the outer side of the cloth where the edge ends up. far: an edge that
    is further from the cloth than this stays. strip: colour of a narrow strip from the edge into the cloth where the edge belongs to
    head or neck, which no garment may move. The build comes to it last, when all hidden skin has gone and the edge is where it stays.
    """
    b, usual = w.body, w.body.conceal

    def conceal(*a, **k):
        usual(*a, **k)
        _bend_rim(w, on, box, reach, deep, far, strip)

    b.conceal = conceal


def _bend_rim(w, on, box, reach, deep, far, strip):
    b = w.body
    _, one, same = np.unique(np.round(b.v, 5), axis=0, return_index=True, return_inverse=True)
    t = one[same.ravel()][b.tri[~b.gone]]
    e = np.sort(np.concatenate((t[:, :2], t[:, 1:], t[:, ::2])), axis=1)
    edge, count = np.unique(e, axis=0, return_counts=True)
    edge = edge[count == 1]
    edge = edge[np.all([(b.v[edge][..., k] > a) & (b.v[edge][..., k] < c) for k, (a, c) in enumerate(box)], axis=0).all(axis=1)]
    rim = b.v[np.unique(edge)]
    if not len(rim):
        raise ValueError(f'{w.p.i:02d} has no open edge in {box}')
    points, faces, weights = [], [], []
    for piece in w.named(on):                                            # only the side one sees
        f = np.asarray(piece.faces)
        f = np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]]))
        q = piece.v[f]
        middle = q.mean(axis=1)
        out = g.dot(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), middle - w.spine(middle[:, 2]) + [0., 0., .05]) > 0.
        faces.append(f[out] + sum(map(len, points)))
        points.append(piece.v)
        weights.append(g.dense(piece.w))
    skin = g.Skin(np.concatenate(points), np.concatenate(faces), np.concatenate(weights))
    free = ~(b.head | (b.neck > .59))                                    # head and neck belong to the face stage, the build stops if they move
    near = np.flatnonzero(free & np.all([(b.v[:, k] > a - reach) & (b.v[:, k] < c + reach) for k, (a, c) in enumerate(box)], axis=0))
    away = np.array([np.linalg.norm(rim - q, axis=1).min() for q in b.v[near]])
    near, away = near[away < reach], away[away < reach]
    at, n, _, high = skin.nearest(b.v[near])
    move = np.where(((high > -deep) & (high < far))[:, None], at - n * deep - b.v[near], 0.) * g.step(reach, .25 * reach, away)[:, None]
    v = b.v.copy()
    v[near] += move
    print(f'HIDE RIM: {len(rim)} points of the edge, {int((np.linalg.norm(move, axis=1) > 5e-4).sum())} points bend in by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)
    b.reshape(v)
    held = edge[~free[edge].all(axis=1)] if strip else edge[:0]
    if len(held):
        _strip(w, on[0] + ' hair end', b, held, skin, deep, strip)


def _strip(w, name, b, edge, skin, deep, colour):
    """A strip from every one of these edges to below the outer side of the cloth, seen from both sides."""
    ends = np.unique(edge)
    top = b.v[ends]
    at, n, _, _ = skin.nearest(top)
    low, table = at - n * deep, np.concatenate((b.w[ends], skin.weigh(top)))
    out = g.unit((top - w.spine(top[:, 2])) * [1., 1., 0.])
    k, many = np.searchsorted(ends, edge), len(ends)
    face = np.stack((k[:, 0], k[:, 1], k[:, 1] + many, k[:, 0] + many), axis=1)
    v = np.concatenate((top, low))
    q = v[face]
    wrong = g.dot(np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0]), out[k].mean(axis=1)) < 0.
    face[wrong] = face[wrong][:, [1, 0, 3, 2]]
    long = np.maximum(np.linalg.norm(q[:, 1] - q[:, 0], axis=1), .002)
    high = np.maximum(np.linalg.norm(q[:, 3] - q[:, 0], axis=1), .002)
    uv = np.stack((np.stack((0. * long, 0. * long), 1), np.stack((long, 0. * long), 1), np.stack((long, high), 1), np.stack((0. * long, high), 1)), axis=1)
    side = np.concatenate((out, out)) * .0002
    dye = np.tile(np.r_[g.linear(colour), 0.], (4 * many, 1))
    piece = g.Piece(name, 'Linen', np.concatenate((v + side, v - side)), np.concatenate((face, face[:, ::-1] + 2 * many)),
                    np.concatenate((uv, uv[:, ::-1])), dye, np.concatenate((table, table)), kind='trim')
    piece.near = piece.v.copy()
    w.add(piece)
    print(f'HAIR END: a strip along {len(edge)} edges, {1000. * high.min():.0f} to {1000. * high.max():.0f} mm high', flush=True)


OWN = {'straight_back': straight_back, 'flatten': flatten, 'raise_hem': raise_hem, 'hug': hug, 'slim_inside': slim_inside, 'hide_rim': hide_rim}
