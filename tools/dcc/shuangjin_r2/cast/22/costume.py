"""Clean armholes and sound folds for the attendant's robe, steps only he needs."""
import numpy as np

import garment as g


def straight_armholes(w, name, passes=24, thread=None):
    """Let the seams where the sleeves are set in run in one clean line. The panels part along triangles, and on his raised
    shoulder these stood in a zigzag that plain linen shows.

    Only the row of points on the seam and its neighbours slide along the cloth. Its shape stays. thread: colour of small
    stitches along the seam. shell(seams=...) would sew along the old line.
    """
    b, made, piece = w.body, w.shells[name], next(q for q in w.pieces if q.name == name)
    v, tri = made['v'], made['tri']
    if getattr(piece, 'uv', None) is not None:              # panels: triangles whose weave runs on over their common edge
        chart = _panels(tri, np.asarray(piece.uv)[:len(tri), :3])
    else:
        chart = _by_place(w, v, tri)
    arm = (made['w'][tri] @ b.reach).mean(axis=1)
    sleeve = np.array([arm[chart == k].mean() > .55 for k in range(chart.max() + 1)])[chart]
    e = np.sort(np.concatenate((tri[:, :2], tri[:, 1:], tri[:, ::2])), axis=1)
    own = np.tile(np.arange(len(tri)), 3)
    order = np.lexsort((e[:, 0], e[:, 1]))
    same = np.flatnonzero((e[order][1:] == e[order][:-1]).all(axis=1))
    p, q = own[order][same], own[order][same + 1]
    seam = e[order][same][sleeve[p] != sleeve[q]]
    start, skin, edges = v.copy(), g.Skin(v.copy(), tri, made['w']), g.edges_of(tri)
    count = np.maximum(np.bincount(edges.ravel(), minlength=len(v)), 1)[:, None]
    on = np.unique(seam)
    ways = np.maximum(np.bincount(seam.ravel(), minlength=len(v)), 1)[:, None]
    mean = lambda a, e, c: np.stack([np.bincount(e[:, 0], a[e[:, 1], k], len(a)) + np.bincount(e[:, 1], a[e[:, 0], k], len(a)) for k in range(3)], axis=1) / c
    beside = np.zeros(len(v), bool)
    beside[on] = True
    for _ in range(3):
        beside[edges[beside[edges].any(axis=1)]] = True
    beside[on] = False
    beside[np.concatenate(made['loops'])] = False
    x = v.copy()
    for k in range(passes):
        x[on] += .5 * (mean(x, seam, ways)[on] - x[on])
        x[beside] += .4 * (mean(x, edges, count)[beside] - x[beside])
        if k % 6 == 5:
            rows = np.concatenate((on, np.flatnonzero(beside)))
            x[rows] = skin.nearest(x[rows])[0]
    move = x - start
    v += move
    piece.v = piece.v + move[made['owner']]
    if getattr(piece, 'near', None) is not None and len(piece.near) == len(piece.v):
        piece.near = piece.near + move[made['owner']]
    made.update(n=b.vertex_normals(v, tri), skin=g.Skin(v, tri, made['w']))
    b.trees.clear()
    if thread:
        import costume_quilt
        n, near = made['n'], {}
        for i, j in seam.tolist():
            near.setdefault(i, []).append(j)
            near.setdefault(j, []).append(i)
        left = set(near)
        while left:
            line = [left.pop()]
            while True:
                go = [j for j in near[line[-1]] if j in left]
                if not go:
                    break
                left.discard(go[0])
                line.append(go[0])
            line = np.r_[line, line[:1]]
            run, a, c = g.lengths(v[line]), line[:-1], line[1:]
            if len(line) > 12:
                w.add(costume_quilt.stitches(f'{name} seam', v[a], v[c], g.unit(n[a] + n[c]), run[:-1], run[1:], made['w'][a], dict(pitch=.0068, thread=thread, seed=22)))
    print(f'STRAIGHT ARMHOLES {name}: {len(on)} points on both seams, moved by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def round_folds(w, names, pose='idle', keep=(1, 28), follow=(), stubborn=False):
    """Take the ears off the hanging sleeves in the crook of the elbow and round off their sharpest folds. Where cloth turns in
    less than its own thickness, outer side and lining change places, and flecks of the one show on the other.

    pose: the one they were draped in. keep: rows between these may move. The first is sewn to the robe, the last carry the
    facing.
    follow: ends of the names of trims that lie on the sleeve and go along with it. stubborn: a fold that will not go smooth
    pulls more and more of its neighbourhood along.
    """
    b = w.body
    for piece in w.named(names):
        rows, cols, _ = piece.notes['ring']
        size, table = rows * cols, g.dense(piece.w)
        x = b.move(piece.v, table, pose)
        old = x[:size].copy()
        face, back, said = _rounded(x[:size].reshape(rows, cols, 3), x[size:2 * size].reshape(rows, cols, 3), keep, stubborn=stubborn)
        x[:size], x[size:2 * size] = face.reshape(-1, 3), back.reshape(-1, 3)
        piece.v = b.unpose(x, table, pose)
        for trim in w.named([f'{piece.name} {end}' for end in follow]):
            ties = g.dense(trim.w)
            y = b.move(trim.v, ties, pose)
            trim.v = b.unpose(y + _carried(y, old, x[:size] - old), ties, pose)
        print(f'ROUND FOLDS {piece.name}: {said}', flush=True)


def _carried(points, old, move, count=6):
    """How far the cloth below went, at points that lie on it."""
    out = np.empty_like(points)
    for k, p in enumerate(points):
        d = np.linalg.norm(old - p, axis=1)
        near = np.argpartition(d, count)[:count]
        much = 1. / (d[near] + .002)
        out[k] = (move[near] * much[:, None]).sum(axis=0) / much.sum()
    return out


def _rounded(face, back, keep, ear=.010, rounds=160, stubborn=False):
    """The two sides of a ring sheet without ears and without places where they cross, and a line for the log."""
    rows, cols = face.shape[:2]
    mid, half = (face + back) / 2., np.linalg.norm(face - back, axis=2)[..., None] / 2.
    half = np.minimum(half, 1.3 * np.median(half))
    start, free = mid.copy(), np.zeros(rows)
    free[keep[0]:keep[1]] = 1.
    free[keep[0]], free[keep[1] - 1] = .5, .5
    ring = lambda a, k: np.roll(a, k, axis=1)
    way = face - back

    def even(a):
        out = a.copy()
        out[1:-1] = .25 * (a[:-2] + a[2:]) + .25 * (ring(a, 1) + ring(a, -1))[1:-1]
        return out

    def sides(mid):
        wrap = np.concatenate((mid[:, -1:], mid, mid[:, :1]), axis=1)
        n = g.normals(wrap)[:, 1:-1]
        return n if np.mean(g.dot(n, way)) > 0. else -n

    def swapped(mid, n):
        """Which points belong to a triangle whose sides lie the wrong way round, or nearly so."""
        f, r, bad = mid + n * half, mid - n * half, np.zeros((rows, cols), bool)
        low = np.arange(rows) < rows - 1
        for corners in ((0, 0), (0, 1), (1, 0)), ((1, 1), (1, 0), (0, 1)):
            p, q, t = (np.roll(f, (-i, -j), axis=(0, 1)) for i, j in corners)
            off = sum(np.roll(f - r, (-i, -j), axis=(0, 1)) for i, j in corners) / 3.
            k = g.dot(g.unit(np.cross(q - p, t - p)), off)
            k = (k * np.sign(np.median(k[low])) < .0008) & low[:, None]
            for i, j in corners:
                bad |= np.roll(k, (i, j), axis=(0, 1))
        return bad

    before = int(swapped(mid, sides(mid))[keep[0]:keep[1]].sum())
    # An ear is what stands far off the sleeve's own soft outline.
    soft = mid.copy()
    for _ in range(60):
        soft += (.8 * free)[:, None, None] * (even(soft) - soft)
    off = mid - soft
    far = np.linalg.norm(off, axis=2)
    cap = g.lerp(ear, .030, g.step(16., 24., np.arange(rows)))[:, None]
    much = np.where(far > cap, cap * (1. + .25 * np.tanh((far - cap) / cap)) / np.maximum(far, 1e-9), 1.)
    mid = soft + off * much[..., None]
    n = sides(mid)
    for turn in range(3 * rounds if stubborn else rounds):
        k = swapped(mid, n) & (free > 0.)[:, None]
        if not k.any():
            break
        for _ in range(1 + (turn // 60 if stubborn else 0)):
            k = k | ring(k, 1) | ring(k, -1) | np.roll(k, 1, 0) | np.roll(k, -1, 0)
        mid = mid + (.7 * k * free[:, None])[..., None] * (even(mid) - mid)
        n = sides(mid)
    left, moved = int(swapped(mid, n)[keep[0]:keep[1]].sum()), np.linalg.norm(mid - start, axis=2)
    touched = (moved > 1e-5)[..., None]
    return np.where(touched, mid + n * half, face), np.where(touched, mid - n * half, back), \
        f'{before} points at swapped sides, {left} left, moved by at most {1000. * moved.max():.0f} mm, {1000. * np.median(moved[keep[0]:keep[1]]):.0f} in the middle'


def drop_cuff(w, upto=.600, hang=1.268, end=.645):
    """Take off what the sculpted figure still has of its old sleeve above both hands. The narrow under sleeve covers the arm there,
    and a cuff goes over the place where the hand begins.

    upto: metres from the middle of the body, bind pose, the old sleeve goes as far as that. hang, end: tongues of it hang lower
    than this height out to `end`, and go too.
    """
    b = w.body
    middle, arm = b.v[b.tri].mean(axis=1), b.arm[b.tri].min(axis=1) > .5
    out = abs(middle[:, 0])
    old = arm & (out > .44) & ((out < upto) | (out < end) & (middle[:, 2] < hang)) & ~b.gone
    b.gone |= old
    b.trees.clear()
    print(f'DROP CUFF: {int(old.sum())} triangles of the old sleeves taken off above the hands', flush=True)


def hide_rim(w, on, box, reach=.022, deep=.004, far=.03, strip=None):
    """Let the open edge of sculpted hair end inside the clothes it lies on. It stood off them, and from the side one saw the cut.

    on: names of the garments below it. box: [[left, right], [front, back], [low, high]], bind pose, where the edge runs. reach: how much
    of the hair beside the edge bends in with it. deep: metres below the outer side of the cloth where the edge ends up. far: an edge that
    is further from the cloth than this stays. strip: colour of a narrow strip from the edge into the cloth where the edge still shows,
    because head and neck may not be moved by a garment. The build comes to it last, when all hidden skin has gone and the edge is where it stays.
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
    seen = (skin.nearest(b.v[edge].reshape(-1, 3))[3] > -.001).reshape(-1, 2)
    held = edge[(seen | ~free[edge]).any(axis=1)] if strip else edge[:0]
    if len(held):
        ways = {(int(i), int(j)) for i, j in np.concatenate((t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]))}
        held = np.array([(i, j) if (i, j) in ways else (j, i) for i, j in held.tolist()])      # as its own triangle runs
        _strip(w, on[0] + ' hair end', b, held, skin, deep, strip)


def _strip(w, name, b, edge, skin, deep, colour):
    """A strip from every one of these edges to below the outer side of the cloth, seen from both sides."""
    ends = np.unique(edge)
    top = b.v[ends]
    at, n, _, _ = skin.nearest(top)
    low, table = at - n * deep, np.concatenate((b.w[ends], skin.weigh(top)))
    k, many = np.searchsorted(ends, edge), len(ends)
    face = np.stack((k[:, 1], k[:, 0], k[:, 0] + many, k[:, 1] + many), axis=1)      # goes on with the outer side of the hair
    v = np.concatenate((top, low))
    q = v[face]
    long = np.maximum(np.linalg.norm(q[:, 1] - q[:, 0], axis=1), .002)
    high = np.maximum(np.linalg.norm(q[:, 3] - q[:, 0], axis=1), .002)
    uv = np.stack((np.stack((0. * long, 0. * long), 1), np.stack((long, 0. * long), 1), np.stack((long, high), 1), np.stack((0. * long, high), 1)), axis=1)
    n = np.zeros_like(v)
    np.add.at(n, face.ravel(), np.repeat(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]), 4, axis=0))
    side = g.unit(n) * .0002
    dye = np.tile(np.r_[g.linear(colour), 0.], (4 * many, 1))
    piece = g.Piece(name, 'Linen', np.concatenate((v + side, v - side)), np.concatenate((face, face[:, ::-1] + 2 * many)),
                    np.concatenate((uv, uv[:, ::-1])), dye, np.concatenate((table, table)), kind='trim')
    piece.near = piece.v.copy()
    w.add(piece)
    print(f'HAIR END: a strip along {len(edge)} edges, {1000. * high.min():.0f} to {1000. * high.max():.0f} mm high', flush=True)


def slim_under(w, sleeve, side, share=.82):
    """Draw the narrow under sleeve in towards the arm. With the forearm level the wide sleeve lies on it, and it came out through the top."""
    from costume_robe import _along
    piece = w.named(sleeve)[0]
    at = _along(w.body, side, piece.v)[1]
    piece.v = at + (piece.v - at) * share
    if piece.near is not None:
        piece.near = at + (piece.near - at) * share
    print(f'SLIM UNDER {sleeve}: to {100. * share:.0f} % of its width', flush=True)


def wrist_cuff(w, name, side, sleeve, colour, start=.154, end=.203, most=(.063, .034), tile='Linen', gap=.0018, thick=.0022, rows=12, columns=44, seed=71):
    """A plain cuff from the narrow under sleeve to where the hand begins. It closes the wrist where an old sleeve was taken off.

    The arm is round and the hand is flat, so every ring is an oval laid round what is there, and never a measured outline: beside
    the hole such a line would jump. sleeve: name of the under sleeve. start, end: metres from the elbow joint. most: half widths it
    never exceeds, across and up, so that it hugs the hand and does not flare round the thumb. gap: room over the hand.
    """
    b, under = w.body, w.named(sleeve)[0]
    a, c = b.joint('lowerarm_' + side), b.joint('hand_' + side)
    way = g.unit(c - a)
    up = g.unit(np.array([0., 0., 1.]) - way * way[2])
    across = np.cross(way, up)
    split = lambda p: ((p - a) @ way, (p - a) @ across, (p - a) @ up)
    v = b.v[np.unique(b.tri[~b.gone])]
    t, x, y = split(v)
    mine = (t > start) & (t < end + .02) & (np.hypot(x, y) < .11)
    t, x, y = t[mine], x[mine], y[mine]
    s, sx, sy = split(under.v)
    arm = float(np.quantile(np.hypot(sx, sy)[s > start - .02], .98)) + .001
    at = np.linspace(start, end, rows)
    shape = np.tile([0., 0., arm, arm], (rows, 1))                        # middle and half widths, across and up
    for k, q in enumerate(at):
        near = abs(t - q) < .008
        if near.sum() > 20 and np.ptp(x[near]) > arm:                    # enough of the hand is there to lay an oval round it
            low, high = np.array([x[near].min(), y[near].min()]), np.array([x[near].max(), y[near].max()])
            shape[k] = [*(low + high) / 2., *np.maximum((high - low) / 2., [arm, .8 * arm])]
    shape[:, 2:] = np.minimum(shape[:, 2:], most)
    for _ in range(4):
        shape[1:-1] = (shape[:-2] + 2. * shape[1:-1] + shape[2:]) / 4.
    inside = lambda k, near: ((abs((x[near] - shape[k, 0]) / shape[k, 2]) ** 2.4 + abs((y[near] - shape[k, 1]) / shape[k, 3]) ** 2.4) ** (1. / 2.4)).max(initial=0.)
    more = np.array([np.clip(inside(k, abs(t - q) < .006), 1., 1.10) for k, q in enumerate(at)])
    more = np.maximum(more, np.convolve(np.pad(more, 1, 'edge'), [.25, .5, .25], 'valid'))
    turn = np.linspace(-np.pi, np.pi, columns, endpoint=False)
    oval = lambda f: np.sign(f) * abs(f) ** (2. / 2.4)
    px = shape[:, :1] + (shape[:, 2:3] * more[:, None] + gap + thick / 2.) * oval(np.sin(turn))[None]
    py = shape[:, 1:2] + (shape[:, 3:4] * more[:, None] + gap + thick / 2.) * oval(np.cos(turn))[None]
    p = a + at[:, None, None] * way + px[..., None] * across + py[..., None] * up
    piece = g.ring_sheet(name, tile, p, g.paint(p, colour, seed, mottle=.05), thick, wear=.2, hem=.0004)
    f = np.asarray(under.faces)
    f = np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]]))
    hand = np.zeros(len(b.v), bool)
    hand[np.unique(b.tri[~b.gone])] = True
    mostly = b.w[hand & (b.arm > .5) & (abs((b.v - a) @ way - end) < .012) & (np.linalg.norm(b.v - c, axis=1) < .11)].mean(axis=0)
    table = g.Skin(under.v, f, g.dense(under.w)).weigh(p.reshape(-1, 3)).reshape(rows, columns, -1)
    w.add(g.spread_ring(piece, g.lerp(table, mostly / mostly.sum(), g.step(start + .02, end - .015, at)[:, None, None])))
    print(f'WRIST CUFF {name}: {1000. * arm:.0f} mm round the arm, {1000. * (shape[-1, 2] * more[-1]):.0f} by {1000. * (shape[-1, 3] * more[-1]):.0f} at the hand', flush=True)


def lay_trims(w, sleeve, trims, higher=.003, room=.0075, pose='idle'):
    """Lay the facing and the woven edge of a hanging sleeve again, a little higher. In the tightest folds of the mouth their two
    sides had changed places, and the sleeve came out through them. They now follow a mouth with rounder folds.

    trims: {end of the name: [metres from the mouth, width, height above the sleeve]}, as hanging_sleeve makes them.
    higher: added to that height. room: a fold this tight, metres, is rounded for them. The sleeve itself stays.
    """
    from costume_robe import _ring_band
    b, piece = w.body, w.named(sleeve)[0]
    rows, cols, _ = piece.notes['ring']
    size, table = rows * cols, g.dense(piece.w)
    x = b.move(piece.v, table, pose)
    face, back = x[:size].reshape(rows, cols, 3), x[size:2 * size].reshape(rows, cols, 3)
    q, thick = (face + back) / 2., np.median(np.linalg.norm(face - back, axis=2))
    longer = np.concatenate((q, 2. * q[-1:] - q[-2:-1]))                               # so that the mouth is not an end
    n = np.stack([np.roll(longer, -1, 1) - np.roll(longer, 1, 1), np.gradient(longer, axis=0)])
    n = g.unit(np.cross(n[0], n[1]))
    n = n * np.sign(np.median(g.dot(n[:-1], face - back)))
    up, down, said = _rounded(longer + n * room, longer - n * room, (rows - 11, rows + 1), ear=.03, rounds=240)
    round_ = ((up + down) / 2.)[:rows]
    run = g.lengths(q[:, cols // 2])
    for end, (far, wide, lift) in trims.items():
        at = np.interp(run[-1] - far - np.linspace(wide, 0., 4), run, np.arange(rows))
        made, one = _ring_band(end, 'Silk', round_, table[:size].reshape(rows, cols, -1), at, thick * .5 + lift + higher, '000000', 0), w.named(f'{sleeve} {end}')[0]
        if len(made.v) != len(one.v):
            raise ValueError(f'{one.name}: {len(one.v)} points, the new one has {len(made.v)}')
        old = b.move(one.v, g.dense(one.w), pose)
        one.v = b.unpose(made.v, g.dense(one.w), pose)
        print(f'LAY TRIMS {one.name}: moved by {1000. * np.median(np.linalg.norm(made.v - old, axis=1)):.0f} mm, at most {1000. * np.linalg.norm(made.v - old, axis=1).max():.0f}. Mouth: {said}', flush=True)


def _panels(tri, uv):
    """The panel of every triangle, from the places where the weave breaks off."""
    import strip
    a, c, d = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [2, 0]])), np.concatenate((uv[:, :2], uv[:, 1:], uv[:, [2, 0]])), np.tile(np.arange(len(tri)), 3)
    turn = a[:, 0] > a[:, 1]
    a[turn], c[turn] = a[turn][:, ::-1], c[turn][:, ::-1]
    order = np.lexsort((a[:, 0], a[:, 1]))
    a, c, d = a[order], c[order], d[order]
    same = np.flatnonzero((a[1:] == a[:-1]).all(axis=1) & (abs(c[1:] - c[:-1]).max(axis=(1, 2)) < 1e-5))
    pairs = np.stack((d[same], d[same + 1], d[same + 1]), axis=1)
    return np.unique(strip.islands(len(tri), pairs), return_inverse=True)[1]


def _by_place(w, v, tri):
    from costume_shell import _sleeve
    sleeve = _sleeve(w, v, tri)[tri].mean(axis=1) > 0.
    return np.where(sleeve, 1 + (v[tri].mean(axis=1)[:, 0] > 0.), 0)


OWN = {'straight_armholes': straight_armholes, 'round_folds': round_folds, 'drop_cuff': drop_cuff, 'hide_rim': hide_rim, 'slim_under': slim_under, 'wrist_cuff': wrist_cuff, 'lay_trims': lay_trims}
