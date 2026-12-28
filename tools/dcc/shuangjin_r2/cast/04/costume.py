"""Steps of 04's own: the front of a knee gives way behind the torn hem of the tunic, and the hem stands out over it."""
import numpy as np

import core
import costume_cloth
import garment as g


def set_back(w, side, low, high, much, sharp=(-.15, .6)):
    """Set the front of a trouser leg back, where an apron hides it. Seen from the side and from behind the leg keeps its shape.

    low, high: heights between which this grows to `much` metres. sharp: from where to where round the leg, 1 is straight ahead.
    """
    piece = w.named('Trouser leg_' + side)[0]
    rows, cols, _ = piece.notes['ring']
    middle = piece.near[:rows * cols].reshape(rows, cols, 3).mean(axis=1)
    middle = middle[np.argsort(middle[:, 2])]

    def back(p):
        out = p[:, :2] - np.stack([np.interp(p[:, 2], middle[:, 2], middle[:, k]) for k in (0, 1)], axis=1)
        ahead = -out[:, 1] / np.maximum(np.linalg.norm(out, axis=1), 1e-6)              # -Y is the front
        return np.c_[np.zeros(len(p)), much * g.step(low, high, p[:, 2]) * g.step(*sharp, ahead), np.zeros(len(p))]

    move = back(piece.near)
    piece.v, piece.near = piece.v + move, piece.near + move
    print(f'SET BACK {piece.name}: by {1000. * np.linalg.norm(move, axis=1).max():.0f} mm in front', flush=True)


def wider_hem(w, name, side, low, high, much, turn):
    """Let a hem stand further out just above the knee, so that a bent knee stays under it. Its fringe goes along.

    side: whose leg hangs behind it. low, high: from `high` down to `low` this grows to `much` metres. turn: [a, b, c, d] degrees
    round the body, 0 in front and 90 at the left: it grows from a to b and ends from c to d.
    """
    b = w.body
    knee, hip = b.joint('calf_' + side), b.joint('thigh_' + side)

    def out(p):
        t = np.clip((p[:, 2] - knee[2]) / (hip[2] - knee[2]), -1., 1.)[:, None]
        way = (p - knee - (hip - knee) * t) * [1., 1., 0.]
        way /= np.maximum(np.linalg.norm(way, axis=1), 1e-6)[:, None]
        at = np.degrees(np.arctan2(p[:, 0], -p[:, 1])) % 360.
        return way * (much * g.step(high, low, p[:, 2]) * g.step(turn[0], turn[1], at) * g.step(turn[3], turn[2], at))[:, None]

    for piece in w.pieces:
        if piece.name.startswith(name):
            move = out(piece.v)
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
            print(f'WIDER HEM {piece.name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def open_slit_torn(w, pairs, **rules):
    """open_slit(), and then every fringe of these panels moves with the last row of its panel, point by point."""
    names = [n for pair in pairs for n in pair]

    def hem(name):
        piece = w.named(name)[0]
        rows, cols, _ = piece.notes['grid']
        last = np.arange((rows - 1) * cols, rows * cols)
        return piece.v[last].copy(), g.dense(piece.w)[last]

    before = {n: hem(n)[0] for n in names}
    costume_cloth.open_slit(w, pairs, **rules)
    for piece in w.pieces:
        name = piece.name[:-5]
        if not piece.name.endswith(' fray') or name not in before:
            continue
        now, table = hem(name)
        cols, own = len(now), len(piece.v) // 3
        pick = np.unique(np.r_[np.arange(0, cols, round((cols - 1) / (own - 1))), cols - 1])
        move = np.tile((now - before[name])[pick], (3, 1))
        piece.v, piece.w = piece.v + move, np.tile(table[pick], (3, 1))
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'OPEN SLIT TORN {piece.name}: its threads go by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def shift(w, names, at, reach, move):
    """Move one small place of some pieces together, so that their order stays, and let that fade out over `reach` metres: a corner
    of the coat under the belt, or a fold of the mantle back into the sleeve that it came through.
    at: its middle, move: [x, y, z] metres, both in the bind pose.
    """
    for piece in w.pieces:
        if piece.name.removesuffix(' fray') not in names:
            continue
        k = g.step(reach, .35 * reach, np.linalg.norm(piece.v - np.asarray(at), axis=1))[:, None]
        way = np.asarray(move, 'd')
        piece.v = piece.v + k * way
        if piece.near is not None:
            piece.near = piece.near + k * way
        print(f'SHIFT {piece.name}: {int((k > .5).sum())} points', flush=True)


def lay_flat_round(w, name, at, reach, rounds, pose='stance'):
    """lay_flat() for a closed roll such as a hood. Its first and last row are the same places twice, so they are smoothed as one,
    or the seam would open. at: the middle in the bind pose, reach: metres round it.
    """
    b, piece = w.body, w.named(name)[0]
    table = g.dense(piece.w)
    _, first, one = np.unique(np.round(piece.v / 2e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    one = one.ravel()
    e = one[g.edges_of(np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)[:, :3])]
    e = np.unique(np.sort(e[e[:, 0] != e[:, 1]], axis=1), axis=0)
    p = b.move(piece.v, table, pose)
    x = p[first]
    k = g.step(reach, .45 * reach, np.linalg.norm(piece.v[first] - np.asarray(at), axis=1))[:, None]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(x)), 1)[:, None]
    for _ in range(rounds):
        mean = np.stack([np.bincount(e[:, 0], x[e[:, 1], c], len(x)) + np.bincount(e[:, 1], x[e[:, 0], c], len(x)) for c in range(3)], axis=1) / count
        x = x + .6 * k * (mean - x)
    new = b.unpose(p + (x - p[first])[one], table, pose)
    move = new - piece.v
    piece.v, piece.near = new, piece.near + move if piece.near is not None else None
    print(f'LAY FLAT ROUND {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def full_width(w, name, back, front, lap=(.036, .028), slit=((.76, .60), (.56, .47)), off=.0078, near=.09):
    """Lay the right rear panel of a coat anew between its neighbours: over the back panel, under the front one, with a level upper edge.
    It fell too narrow, so that the side stood open to the hip and from behind it looked like a strip.

    lap: metres that it covers of `back` and lies under `front`. slit: heights between which each lap runs out downwards. off: metres
    between the middles of two layers. near: metres from an edge in which the panel takes the neighbour's distance from the body.
    Angles go round the pelvis in the bind pose, from the front over the person's left. The weave is widened with the cloth.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size = rows * cols
    c = b.joint('pelvis') * [1., 1., 0.]

    def polar(q):
        q = q - c
        return np.degrees(np.arctan2(q[..., 0], -q[..., 1])) % 360., np.hypot(q[..., 0], q[..., 1]), q[..., 2]

    def edge(other, last):
        """Angle and distance of the edge of a neighbour at each height, evened."""
        q = w.named(other)[0]
        r, k, _ = q.notes['grid']
        a, far, z = (e.reshape(r, k) for e in polar(.5 * (q.v[:r * k] + q.v[r * k:2 * r * k])))
        a = a if last else np.where(a < 90., a + 360., a)                # the front panel runs over the middle
        side = a.argmax(axis=1) if last else a.argmin(axis=1)
        i = np.arange(r)
        inner = [np.clip(side + s * n, 0, k - 1) for s in (-1, 1) for n in range(6)]
        order = np.argsort(z[i, side])
        smooth = lambda e: np.convolve(np.pad(e[order], 3, 'edge'), np.ones(7) / 7., 'valid')
        most = (np.max if last else np.min)([far[i, j] for j in inner], axis=0)[order]
        wide = np.pad(most, 4, 'edge')
        most = (np.max if last else np.min)([wide[n:n + r] for n in range(9)], axis=0)                # a bunched corner counts for the rows beside it
        return z[i, side][order], smooth(a[i, side]), np.convolve(np.pad(most, 3, 'edge'), np.ones(7) / 7., 'valid')

    mid = .5 * (piece.v[:size] + piece.v[size:2 * size]).reshape(rows, cols, 3)
    a, far, z = polar(mid)
    turned = a[:, 0].mean() > a[:, -1].mean()                     # column 0 lies at the front
    if turned:
        a, far, z = a[:, ::-1], far[:, ::-1], z[:, ::-1]
    # The upper corner was bunched: heights go on evenly from the inside of the panel.
    run = np.cumsum(np.r_[0., np.linalg.norm(np.diff(mid[:, ::-1] if turned else mid, axis=1), axis=2).mean(axis=0)])
    inside = np.abs(run - .13).argmin()
    k = g.step(.21, .05, run)[None]
    high = np.sort(z[:, inside])[::-1]
    steps = np.diff(high)
    steps = np.convolve(np.pad(steps, 10, 'edge'), np.ones(21) / 21., 'valid')
    high = (high[0] + np.r_[0., np.cumsum(steps) * (high[-1] - high[0]) / steps.sum()])[:, None]
    z = g.lerp(z, high, k)
    (zb, ab, fb), (zf, af, ff) = edge(back, True), edge(front, False)
    row = z.mean(axis=1)
    lap_b, lap_f = (l * g.step(e[1], e[0], row) for l, e in zip(lap, slit))
    end_b = np.interp(row, zb, ab) - np.degrees(lap_b / np.interp(row, zb, fb))
    end_f = np.interp(row, zf, af) + np.degrees(lap_f / np.interp(row, zf, ff))
    low, top = a.min(axis=1), a.max(axis=1)
    t = np.clip((a - low[:, None]) / (top - low)[:, None], 0., 1.)
    t = g.lerp(t, np.maximum.accumulate(run / run[-1])[None], k)
    even = lambda e: np.convolve(np.pad(e, 4, 'edge'), np.ones(9) / 9., 'valid')
    end_b, end_f = even(np.minimum(end_b, low + 4.)), even(np.maximum(end_f, top))
    new = end_b[:, None] + t * (end_f - end_b)[:, None]
    wide = far * np.radians(new - end_b[:, None]), far * np.radians(end_f[:, None] - new)
    over, under = (np.interp(row, h, f)[:, None] + s * off for h, f, s in ((zb, fb, 1.), (zf, ff, -1.)))
    kb, kf = (g.step(near, .4 * near, e) for e in wide)
    far = g.lerp(far, np.maximum(over, g.lerp(far, over, .7)), kb)
    far = g.lerp(far, np.minimum(under, far), kf)
    for _ in range(2):
        far[1:-1] = .25 * far[:-2] + .5 * far[1:-1] + .25 * far[2:]
    for _ in range(14):                                                 # along the edge over the back panel, whose own corner is bunched
        wide = np.pad(far, 1, 'edge')
        even_ = np.maximum(.25 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]), np.where(kb > .5, over, 0.))
        far = far + .7 * kb * (even_ - far)
    turn = np.radians(new)
    q = np.stack((np.sin(turn) * far, -np.cos(turn) * far, z), axis=-1) + c
    if turned:
        q = q[:, ::-1]
    count = (rows - 1) * (cols - 1)
    uv = np.empty((size, 2))
    if piece.uv is not None:
        uv[piece.faces[:count].ravel()] = piece.uv[:count].reshape(-1, 2)
        uv = uv.reshape(rows, cols, 2)
        grow = np.linalg.norm(np.diff(q, axis=1), axis=2).sum(axis=1) / np.linalg.norm(np.diff(mid, axis=1), axis=2).sum(axis=1)
        uv[..., 0] = uv[..., :1].mean(axis=1) + (uv[..., 0] - uv[..., :1].mean(axis=1)) * np.maximum(grow, 1.)[:, None]
    else:
        uv = np.stack(np.meshgrid(np.arange(cols) * .01, np.arange(rows) * .01), axis=-1)
    dye = lambda e: piece.dye[e:e + size].reshape(rows, cols, 4)
    way = (q - c) * [1., 1., 0.]
    thick = np.linalg.norm(piece.v[:size] - piece.v[size:2 * size], axis=1)
    table = g.dense(piece.w)[:size].reshape(rows, cols, -1)
    near_top = np.maximum(kb[:, ::-1] if turned else kb, .5)[..., None] * g.step(.22, .12, high[0] - (z[:, ::-1] if turned else z))[..., None]
    for _ in range(40):                                                  # the corner had weights as bunched as its cloth
        wide = np.pad(table, ((1, 1), (1, 1), (0, 0)), 'edge')
        table = table + near_top * (.25 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]) - table)
    made = g.spread(g.sheet(name, piece.tile, q, uv[..., 0], uv[..., 1], dye(0), float(np.median(thick)), .001, lining=dye(size), wear=0., out=g.unit(way), kind=piece.kind),
                    table.reshape(size, -1))
    move, flat = (q - mid).reshape(-1, 3), mid.reshape(-1, 3)
    for fray in [f for f in w.pieces if f.name == name + ' fray']:
        by = np.array([np.linalg.norm(flat - v, axis=1).argmin() for v in fray.v])
        fray.v = fray.v + move[by]
    for key in ('v', 'faces', 'uv', 'dye', 'w', 'near', 'notes'):
        setattr(piece, key, getattr(made, key))
    print(f'FULL WIDTH {name}: rows {rows}, by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def _all_sides(piece, move):
    """The same move for the face, the back and the rim of a grid piece."""
    move = move.reshape(-1, move.shape[-1])
    return np.concatenate((move, move, move[piece.notes['grid'][2]]))


def _along(a, rounds, keep=None):
    """Even a row of things out along the first axis. Both ends stay, and what `keep` (0 to 1) holds."""
    a = a.copy()
    for _ in range(rounds):
        mean = a.copy()
        mean[1:-1] = .25 * a[:-2] + .5 * a[1:-1] + .25 * a[2:]
        a = mean if keep is None else a + keep * (mean - a)
    return a


def edge_in_hand(w, name, pinch=(.0095, -.1185, 1.1785), last=8, fade=((1.245, 1.200), (1.000, 1.085)), long=.0087, pose='stance'):
    """Lead the front edge of the left mantle front between the thumb and the first finger of the right hand, which was an empty ring there.
    The cloth turns towards the viewer at the finger tips, runs through the hand and comes out below it.

    pinch: the gap of 3.3 mm between both tips, in the pose. last: columns up to the edge that go through it. fade: heights above and below
    between which this sets in. long: metres of cloth from column to column that show in the hand.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, _ = piece.notes['grid']
    size, table = rows * cols, g.dense(piece.w)
    p = b.move(piece.v, table, pose)
    mid = (.5 * (p[:size] + p[size:2 * size])).reshape(rows, cols, 3)
    z = mid[:, -last:, 2].mean(axis=1)
    k = np.minimum(g.step(*fade[0], z), g.step(*fade[1], z))
    t = np.arange(cols) - (cols - 1 - last)
    goal = mid.copy()
    at = np.array(pinch)
    turn = np.linspace(0., .5 * np.pi, 7)                                        # forwards through the gap, then round to the left behind the thumb
    way = np.concatenate(([[at[0], at[1] + .013]], np.stack((at[0] - .018 * (1. - np.cos(turn)), at[1] - .016 - .018 * np.sin(turn)), axis=1),
                          [[at[0] - .032, at[1] - .035]]))
    run = g.lengths(way)
    for c in np.flatnonzero(t >= 0):
        goal[:, c, 0], goal[:, c, 1] = (np.interp(t[c] * long, run, way[:, a]) for a in (0, 1))
    move = (goal - mid) * k[:, None, None]
    lead = np.clip(1. + t / 5., 0., 1.)                                          # the columns before it give way
    first = move[:, cols - 1 - last]
    move = np.where((t < 0)[None, :, None], first[:, None] * (lead ** 2 * (3. - 2. * lead))[None, :, None], move)
    v = b.unpose(p + _all_sides(piece, move), table, pose)
    piece.near = piece.near + v - piece.v if piece.near is not None else None
    piece.v = v
    print(f'EDGE IN HAND {name}: by at most {1000. * np.linalg.norm(move, axis=2).max():.0f} mm', flush=True)


def calm_band(w, name, on, rounds=30, lift=.0030, pose='stance'):
    """Even weights for a collar. They changed from place to place, and in the stance the band tore open to 63 mm and closed to 31. In the
    bind pose it is a clean band, which stays. on: the shell under it, from which it keeps `lift` metres in the pose, or as much as it had.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, _ = piece.notes['grid']
    size, table = rows * cols, g.dense(piece.w)
    even = np.repeat(_along(table[:size].reshape(rows, cols, -1).mean(axis=1), rounds)[:, None], cols, axis=1)
    weights = _all_sides(piece, even)
    shell = w.shells[on]
    skin = g.Skin(b.move(shell['v'], g.dense(shell['w']), pose), shell['tri'])
    p = b.move(piece.v, weights, pose)
    face = p[:size].reshape(rows, cols, 3)
    push = np.zeros_like(face)
    for _ in range(3):
        _, m, _, d = skin.nearest((face + push).reshape(-1, 3))
        push = push + (np.where(d > -.012, lift - d, 0.).clip(0.)[:, None] * m).reshape(face.shape)
        push = np.where(np.linalg.norm(push, axis=2, keepdims=True) > .0, push, _along(push, 2))
    v = b.unpose(p + _all_sides(piece, push), weights, pose)
    piece.near = piece.near + v - piece.v if piece.near is not None else None
    piece.v, piece.w = v, weights
    print(f'CALM BAND {name}: out by at most {1000. * np.linalg.norm(push, axis=2).max():.0f} mm', flush=True)


def _surface(w, names):
    """Finished pieces as one skin. Seen from outside a ray meets their outer side first."""
    v, t, n = [], [], 0
    for q in (w.named(k)[0] for k in names):
        f = np.where(q.faces < 0, q.faces[:, :1], q.faces) + n
        v.append(q.v)
        t += [f[:, :3], f[:, [0, 2, 3]]]
        n += len(q.v)
    t = np.concatenate(t)
    return g.Skin(np.concatenate(v), t[(t[:, 0] != t[:, 2]) & (t[:, 1] != t[:, 2])])


def _outside(w, skin, p, reach=.12):
    """Way out from the pelvis for each point, and how far outside the surface lies from it (minus: further in)."""
    way = g.unit((p - w.body.joint('pelvis')) * [1., 1., 0.])
    hit = skin.ray(p + way * reach, -way, 2. * reach)[0]
    return way, np.einsum('ij,ij->i', hit - p, way)


def close_top(w, names, on, top=1.044, deep=.12, off=.0014, layer=.0036, only=None):
    """Bring the upper edge of a skirt panel in against the waist cloth, so that it is held there. It stood 3 to 4 cm off at the back of the
    hip. names: from the innermost panel to the outermost, `layer` metres apart. only: {name: metres} from the
    rear side edge of a panel in which this works; further on hang the case and the ends of the cord. top: height of the edge. deep: metres in which this fades. The
    hip under it has to give way afterwards: settle().
    """
    for at, name in enumerate(names):
        _close_top(w, name, on, top, deep, off + at * layer, (only or {}).get(name))


def _close_top(w, name, on, top, deep, off, only):
    piece = w.named(name)[0]
    rows, cols, _ = piece.notes['grid']
    size = rows * cols
    mid = (.5 * (piece.v[:size] + piece.v[size:2 * size])).reshape(rows, cols, 3)
    edge = mid[0].copy()
    edge[:, 2] = top
    way, far = _outside(w, _surface(w, [on]), edge)
    good = np.isfinite(far)
    far = np.interp(np.arange(cols), np.flatnonzero(good), far[good])
    far = _along(far[:, None], 4)[:, 0]
    first = edge + way * (far + off)[:, None] - mid[0]
    if only:
        side = g.lengths(mid[0]) if mid[0, 0, 1] > mid[0, -1, 1] else g.lengths(mid[0, ::-1])[::-1]
        first = first * g.step(only, .3 * only, side)[:, None]
    run = np.cumsum(np.r_[0., np.linalg.norm(np.diff(mid, axis=0), axis=2).mean(axis=1)])
    k = (1. - np.clip(run / deep, 0., 1.)) ** 2 * (1. + 2. * np.clip(run / deep, 0., 1.))
    move = first[None] * k[:, None, None]
    move[..., 2] = np.minimum(move[..., 2], np.maximum(top - .002 - mid[..., 2], -.02))                  # no crest of it over the edge, among the ropes
    move[0, :, 2] = first[:, 2]
    piece.v = piece.v + _all_sides(piece, move)
    piece.near = piece.near + _all_sides(piece, move) if piece.near is not None else None
    print(f'CLOSE TOP {name}: by at most {1000. * np.linalg.norm(first, axis=1).max():.0f} mm', flush=True)


def cord_on(w, name, on, radius=.0042, sides=8, back=-.06):
    """Lay the turns of a belt rope on what is under them. They kept the place of cloth that lies further in now and hung free of the waist.
    A rope spans a hollow, so each turn is evened outwards. back: only rings behind this y, so that the knot in front stays.
    """
    skin = _surface(w, on)
    for piece in w.named(name):                                          # each turn is a piece of its own
        _cord_on(w, piece, skin, radius, sides, back)


def _cord_on(w, piece, skin, radius, sides, back):
    ring = piece.v[:len(piece.v) // sides * sides].reshape(-1, sides, 3)
    c = ring.mean(axis=1)
    way, far = _outside(w, skin, c)
    far = np.where(np.isfinite(far), far + radius + .0006, 0.).clip(-.060, .008) * g.step(back, back + .05, c[:, 1])
    less = far
    for _ in range(4):
        less = np.maximum(np.convolve(np.pad(less, 4, 'edge'), np.ones(9) / 9., 'valid'), far)
    move = np.repeat(way * less[:, None], sides, axis=0)
    move = np.concatenate((move, np.zeros((len(piece.v) - len(move), 3))))
    piece.v = piece.v + move
    piece.near = piece.near + move if piece.near is not None and len(piece.near) == len(move) else piece.near
    print(f'CORD ON {piece.name}: in by at most {-1000. * less.min():.0f} mm, {len(c)} rings', flush=True)


def _strap_line(rope, cloth, eye, y, radius, thick):
    """The closed way of a strap round a belt rope and down to the eye of a hanger, in the plane y. rope: points of the rope near y on the left,
    cloth: x of the clothes at a height, eye: [x, z]."""
    low, high = rope[:, 2].min(), rope[:, 2].max()
    rx = lambda z: float(np.interp(z, [low, high], [rope[rope[:, 2] < low + 2. * radius, 0].max() - radius, rope[rope[:, 2] > high - 2. * radius, 0].max() - radius]))
    gap = radius + .5 * thick + .0004
    down = [(rx(z) - gap, z) for z in np.linspace(low - .001, high, 5)]
    up = [(rx(z) + gap, z) for z in np.linspace(high, low + .001, 5)]
    crown = [(rx(high) - .5 * gap, high + .0030), (rx(high) + .5 * gap, high + .0030)]
    z_low = np.linspace(eye[1] + .004, low - .008, 3)
    behind = [(max(cloth(z), g.lerp(eye[0], rx(low) - gap, (z - eye[1]) / (low - eye[1])) - .0015) + .5 * thick + .0006, z) for z in z_low]
    front = [(x + thick + .0012, z) for x, z in behind[::-1]]
    path = behind + down + crown + up + front + [(eye[0] + .004, eye[1] - .003), (eye[0], eye[1] - .003), behind[0]]
    return np.array([(x, y, z) for x, z in path])


def hanger_straps(w, group, rope, on, loop='Turned belt loop', wide=.014, thick=.0024, radius=.0042, colour='2F241B', seed=77):
    """Soft straps for a knife that hung from two stiff frames beside the belt: each runs behind the belt rope, over it and down the cloth to the
    old loop, of which only a short eye stays. on: the clothes that they lie on.
    """
    import strip
    gear = w.ctx.gear
    v = core.vertices(gear)
    every = np.flatnonzero(strip.pick(w.ctx, [f'{group}/{loop}']))
    table = g.weights_of(gear, w.body.names)
    for q in (every[v[every, 1] < 0.], every[v[every, 1] >= 0.]):
        v[q], strap = _strap(w, v[q], np.concatenate([k.v for k in w.named(rope)]), on, wide, thick, radius, colour, seed)
        w.add(g.rigid(strap, table[q].mean(axis=0)))
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'HANGER STRAPS {group}', flush=True)


def _strap(w, loop, rope, on, wide, thick, radius, colour, seed):
    """The loop shortened to an eye, and the strap through it."""
    loop = loop.copy()
    low, high = loop[:, 2].min(), loop[:, 2].max()
    loop[:, 2] = low + (loop[:, 2] - low) * (.030 / (high - low))
    y = loop[:, 1].mean()
    near = rope[(rope[:, 0] > 0.) & (np.abs(rope[:, 1] - y) < .012)]
    skins = [_surface(w, [n]) for n in on]

    def cloth(z):
        start = np.array([[.30, y, z]])
        hits = [s.ray(start, np.array([[-1., 0., 0.]]), .28)[0][0, 0] for s in skins]
        return np.nanmax(hits) if np.isfinite(hits).any() else 0.

    line = _strap_line(near, cloth, (loop[:, 0].mean(), low + .024), y, radius, thick)
    run = g.lengths(line)
    at = np.linspace(0., run[-1], int(run[-1] / .005) + 1)
    line = np.stack([np.interp(at, run, line[:, c]) for c in range(3)], axis=1)
    line[1:-1] = .25 * line[:-2] + .5 * line[1:-1] + .25 * line[2:]
    cols = 4
    p = line[:, None] + np.array([0., 1., 0.]) * np.linspace(-.5 * wide, .5 * wide, cols)[None, :, None]
    out = np.cross(np.gradient(line, axis=0), [0., 1., 0.])
    middle = line[:-1].mean(axis=0)
    out = g.unit(out) * np.sign(np.einsum('ij,ij->', out, line - middle))
    u, vv = np.tile(np.linspace(0., wide, cols), (len(at), 1)), np.tile(at[:, None], (1, cols))
    piece = g.sheet('Knife strap', 'Leather', p, u, vv, g.paint(p, colour, seed), thick, .0003, wear=.35, out=np.repeat(out[:, None], cols, axis=1), kind='strap')
    return loop, piece


def lie_over(w, name, on, low=.004, soft=.024, deep=.06, behind=.0, hold=.6, even=14, pose='stance'):
    """Bring a roll out of the cloth that it has sunk into, so that it lies on it with its own edge all along.

    on: the sheet below. What is nearer to it than `soft` metres, or up to `deep` metres inside, is laid between `low` and `soft` above it
    in the old order, and moves with it. behind: only where y is above that in the bind pose, it fades in over 5 cm.
    hold: share of the sheet's weights that it takes where it lies on it. even: rounds in which its edge is smoothed into one line.
    """
    b, piece, cloth = w.body, w.named(name)[0], w.named(on)[0]
    rows, cols, _ = cloth.notes['grid']
    size, f = rows * cols, g.grid_faces(rows, cols)
    table, under = g.dense(piece.w), g.dense(cloth.w)
    face, back = (b.move(cloth.v[k:k + size], under[k:k + size], pose) for k in (0, size))
    skin = g.Skin(face, np.concatenate((f[:, :3], f[:, [0, 2, 3]])), under[:size])
    p = b.move(piece.v, table, pose)
    _, first, one = np.unique(np.round(piece.v / 2e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    one = one.ravel()
    e = one[g.edges_of(np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)[:, :3])]
    e = np.unique(np.sort(e[e[:, 0] != e[:, 1]], axis=1), axis=0)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(first)), 1)[:, None]
    x, where = p[first], g.step(behind, behind + .05, piece.v[first][:, 1])
    side = np.sign(np.mean(g.dot(skin.nearest(face[::7])[1], (face - back)[::7])))             # the way the face of the sheet looks
    touched = np.zeros(len(x))
    for again in range(even):
        co, n, _, d = skin.nearest(x)
        beyond = np.linalg.norm(x - co - n * g.dot(x - co, n)[:, None], axis=1) > .003        # past the border of the sheet, as at the neck
        d, n = d * side, n * side
        want = low + (soft - low) * np.exp(np.minimum(d - soft, 0.) / .02)
        push = np.where((d < soft) & (d > -deep) & ~beyond, want - d, 0.).clip(0.) * where
        touched = np.maximum(touched, push)
        x = x + n * push[:, None]
        if again < even - 1:
            mean = np.stack([np.bincount(e[:, 0], x[e[:, 1], c], len(x)) + np.bincount(e[:, 1], x[e[:, 0], c], len(x)) for c in range(3)], axis=1) / count
            edge = np.maximum(g.step(0., .004, touched), g.step(.022, .008, d) * (d > -deep) * ~beyond * where)
            x = x + .55 * edge[:, None] * (mean - x)
    k = hold * g.step(0., .006, touched)[:, None]
    goal = g.lerp(table[first], skin.weigh(x), k)
    for _ in range(12):                                                    # weights that change from point to point would stretch it
        mean = np.stack([np.bincount(e[:, 0], goal[e[:, 1], c], len(x)) + np.bincount(e[:, 1], goal[e[:, 0], c], len(x)) for c in range(goal.shape[1])], axis=1) / count
        goal = goal + .5 * g.step(0., .1, k) * (mean - goal)
    table = goal[one]
    v = b.unpose(x[one], table, pose)
    piece.near = piece.near + v - piece.v if piece.near is not None else None
    piece.v, piece.w = v, table
    print(f'LIE OVER {name}: {int((touched > 1e-4).sum())} points of {len(x)}, at most {1000. * touched.max():.0f} mm', flush=True)


def pipe_out(w, name, on, radius=.0058, near=.016, clear=.0012, sides=8):
    """Lift a rolled hem out of a sleeve whose wavy edge comes through it. Each ring of the roll moves away from the middle of the arm
    until it covers the cloth within `near` metres. radius, sides: of the roll. clear: metres that it stands over the cloth.
    """
    piece, cloth = w.named(name)[0], w.named(on)[0].v
    ring = piece.v.reshape(-1, sides, 3)
    line = ring.mean(axis=1)
    middle = line.mean(axis=0)
    axis = np.linalg.svd(line - middle, full_matrices=False)[2][2]
    flat = lambda q: q - (q @ axis)[..., None] * axis
    way = g.unit(flat(line - middle))
    need = np.zeros(len(line))
    for k, c in enumerate(line):
        q = cloth[np.linalg.norm(cloth - c, axis=1) < near] - middle
        q = q[np.abs((q - (c - middle)) @ axis) < radius]
        if len(q):
            need[k] = max((q @ way[k]).max() + clear - (c - middle) @ way[k] - .85 * radius, 0.)
    need = np.minimum(need, .010)
    for _ in range(3):
        need = np.maximum(need, .5 * (np.roll(need, 1) + np.roll(need, -1)))
    move = np.repeat(way * need[:, None], sides, axis=0)
    piece.v = piece.v + move
    if piece.near is not None and len(piece.near) == len(move):
        piece.near = piece.near + move
    print(f'PIPE OUT {name}: by at most {1000. * need.max():.1f} mm', flush=True)


def cord_out(w, names, on, gap=(.002, .012), near=.02, pose='stance'):
    """Hang the loose ends of a belt cord in front of the coat, so that they stay there in the walk, when a leg lifts its folds.

    names: the ends and their tassels, on: the panels behind them. gap: metres in front of the cloth at the knot and at the lowest
    tassel. No place hangs nearer to the body than what is above it. near: metres up and down that count for one height.
    """
    b, loose = w.body, w.named(names)
    laid = [b.move(q.v, g.dense(q.w), pose) for q in loose]
    x = np.concatenate(laid)
    cloth = [w.named(n)[0] for n in on]
    base = np.cumsum([0] + [len(q.v) for q in cloth])
    faces = [np.where(q.faces < 0, q.faces[:, :1], q.faces) + k for q, k in zip(cloth, base)]
    tri = np.concatenate([f[:, c] for f in faces for c in ((0, 1, 2), (0, 2, 3)) if f.shape[1] > max(c)])
    tri = tri[(tri[:, 0] != tri[:, 2]) & (tri[:, 1] != tri[:, 2])]
    skin = g.Skin(np.concatenate([b.move(q.v, g.dense(q.w), pose) for q in cloth]), tri)
    hit = skin.ray(x - [0., .25, 0.], np.tile([0., 1., 0.], (len(x), 1)), .5)[0]
    low, top = x[:, 2].min(), x[:, 2].max()
    wish = lambda z: g.lerp(gap[0], gap[1], np.clip((top - z) / (top - low), 0., 1.))
    need = np.where(np.isfinite(hit[:, 1]), x[:, 1] - np.nan_to_num(hit[:, 1]) + wish(x[:, 2]), 0.)
    level = np.arange(top, low - .005, -.005)
    out = np.array([need[abs(x[:, 2] - z) < near].max(initial=0.) for z in level])
    out = np.maximum.accumulate(np.maximum(out, 0.))
    for _ in range(4):
        wide = np.pad(out, 1, 'edge')
        out = np.maximum(out, .5 * (wide[:-2] + wide[2:]))
    for q, v in zip(loose, laid):
        much = np.interp(-v[:, 2], -level, out)
        new = b.unpose(v - much[:, None] * [0., 1., 0.], g.dense(q.w), pose)
        if q.near is not None and len(q.near) == len(new):
            q.near = q.near + new - q.v
        q.v = new
    print(f'CORD OUT: by {1000. * out[0]:.0f} mm at the knot, {1000. * out[-1]:.0f} mm at the end', flush=True)


# Steps that several people use.
shared = core.hook(16, 'costume')
OWN = {'edge_in_hand': edge_in_hand, 'keep_under': shared.keep_under, 'calm_band': calm_band, 'close_top': close_top, 'cord_on': cord_on, 'hanger_straps': hanger_straps, 'unpinch': shared.unpinch, 'pipe_out': pipe_out, 'lie_over': lie_over, 'full_width': full_width, 'cord_out': cord_out, 'lower_tops': shared.lower_tops, 'lay_flat_round': lay_flat_round, 'pulled_folds': shared.pulled_folds, 'lay_flat': shared.lay_flat, 'line_alike': shared.line_alike, 'out_of_sleeve': shared.out_of_sleeve, 'set_back': set_back, 'wider_hem': wider_hem, 'open_slit_torn': open_slit_torn, 'shift': shift}
