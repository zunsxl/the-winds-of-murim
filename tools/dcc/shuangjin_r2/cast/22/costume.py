"""Steps for the attendant's robe: clean armholes, sound folds, cloth that hangs by its own weight, arm bands that hold. Others borrow the last three."""
import numpy as np

import costume_rim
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
    def close(b, t, edge, free, skin):
        seen = (skin.nearest(b.v[edge].reshape(-1, 3))[3] > -.001).reshape(-1, 2)
        held = edge[(seen | ~free[edge]).any(axis=1)]
        if len(held):
            ways = {(int(i), int(j)) for i, j in np.concatenate((t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]))}
            held = np.array([(i, j) if (i, j) in ways else (j, i) for i, j in held.tolist()])      # as its own triangle runs
            _strip(w, on[0] + ' hair end', b, held, skin, deep, strip)

    costume_rim.hide(w, on, box, reach, deep, far, close if strip else None)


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


def _cut_lengths(b, v, e, sleeve, ample, sleeve_ample):
    """The cut of a garment: the length of every edge in the bind pose, a little ample across and along the trunk and the sleeves."""
    d = v[e[:, 1]] - v[e[:, 0]]
    flat = np.stack((np.hypot(d[:, 0], d[:, 1]) * ample[0], d[:, 2] * ample[1]), axis=1)
    bones = np.array([g.unit(b.joint(f'hand_{q}') - b.joint(f'upperarm_{q}')) for q in 'rl'])[(v[e[:, 0], 0] > 0.).astype(int)]
    down = g.dot(d, bones)
    round_ = np.linalg.norm(d - down[:, None] * bones, axis=1)
    return g.lerp(np.linalg.norm(flat, axis=1), np.hypot(round_ * sleeve_ample[0], down * sleeve_ample[1]), sleeve[e].mean(axis=1))


def _slim_form(w, v, x, tri, sleeve, mean, arm, sink, top, even, pose):
    """The form hang() lays the cloth on: the garment itself, evened out, sunk in on the trunk and drawn in round the bones of the arm."""
    b = w.body
    form = x.copy()
    for _ in range(even):
        form += .6 * (mean(form) - form)
    n = b.vertex_normals(form, tri)
    form = form - n * g.lerp(sink, top, g.step(.3, .9, n[:, 2]))[:, None]
    _draw_in_arms(b, v, form, sleeve, arm, pose)
    bare = _bare(w)
    own = b.tri[bare[b.tri].all(axis=1) & ~b.gone & (b.arm[b.tri] > .5).all(axis=1)]
    arms = g.Skin(b.move(b.v, b.w, pose), own) if len(own) else None
    for k in range(4):
        form += .5 * (mean(form) - form)
        if arms and k > 1:                                        # the bare arm in a sleeve is not to come through
            form = np.where((sleeve > .3)[:, None], g.clear(form, arms, .006, .04, 1), form)
    return form


def _draw_in_arms(b, v, form, sleeve, rows, pose):
    """Draw both sleeves of the form in to the radius that rows gives, metres down the arm and radius. Changes form."""
    for side, sign in (('l', 1.), ('r', -1.)):
        own = np.eye(len(b.names))
        joints = [b.move(b.joint(f'{q}_{side}')[None], own[[b.col[f'{q}_{side}']]], pose)[0] for q in ('upperarm', 'lowerarm', 'hand')]
        k = np.flatnonzero((v[:, 0] * sign > 0.) & (sleeve > 0.))
        a, c, h = joints
        one, two = np.linalg.norm(c - a), np.linalg.norm(h - c)
        best = None
        for p, q, long, base in ((a, c, one, 0.), (c, h, two, one)):
            way = (q - p) / long
            at = np.clip((form[k] - p) @ way, 0., long)
            near = p + at[:, None] * way
            far = np.linalg.norm(form[k] - near, axis=1)
            best = (far, near, at + base) if best is None else tuple(np.where((far < best[0]).reshape((-1,) + (1,) * (np.ndim(o) - 1)), m, o) for m, o in zip((far, near, at + base), best))
        far, near, at = best
        size = np.minimum(np.interp(at, rows[:, 0], rows[:, 1]), far - .004)
        goal = near + (form[k] - near) * (size / np.maximum(far, 1e-9))[:, None]
        form[k] += (goal - form[k]) * sleeve[k][:, None]


def _held_edges(w, made, x, s, e, hold, collar, band, cuff):
    """What holds a garment, as hang() reads it, and where that goes: 1 along the collar, the lower edge and the ends of the sleeves,
    0 further in. s: metres down the arm of every point."""
    b, v = w.body, made['v']
    goal, held = x.copy(), np.zeros(len(v))
    for q in made['loops']:
        end = abs(np.median(s[q] - made['ends'](v[q]))) < .04
        if end and band is None:
            continue
        if end:                                                   # the band gathers the sleeve to an even oval
            goal[q] = _oval(x[q], band)
        gap = np.array([np.linalg.norm(v[q] - p, axis=1) for p in v])
        near, first = gap.min(axis=1), gap.argmin(axis=1)
        reach = cuff * 1.35 if end else hold
        share = g.step(reach, .75 * reach if end else .25 * reach, near)
        if collar and not end and np.ptp(v[q, 2]) > .1:
            share = np.maximum(share, _collar_share(w, v, q, near, collar))
        if end:                                                   # what lies under the cuff goes along with its edge, without folds
            flat = np.where((near < 2. * reach)[:, None], _flat(x, e, near < 1.6 * reach), x)
            goal = np.where((near > 0.)[:, None], g.lerp(goal, flat + (goal[q] - x[q])[first], share[:, None]), goal)
        held = np.maximum(held, share)
    return goal, held


def _oval(p, band):
    """The end of a sleeve, gathered by a band to an even oval of that share of its width."""
    c = p.mean(axis=0)
    axis = np.linalg.svd(p - c)[2]
    u, z = (p - c) @ axis[0], (p - c) @ axis[1]
    a = np.arctan2(z, u)
    r = np.hypot(u, z)
    fit = np.stack([np.ones(len(a)), np.cos(2 * a), np.sin(2 * a)], axis=1)
    r = fit @ np.linalg.lstsq(fit, r, rcond=None)[0] * band
    return c + r[:, None] * (np.cos(a)[:, None] * axis[0] + np.sin(a)[:, None] * axis[1])


def _collar_share(w, v, q, near, collar):
    """How much a collar holds of the cloth below it, round the opening q and on to the places in front."""
    low = v[q[np.argmin(v[q, 2])]]
    line = np.array([[low[0], low[2]], *collar[1:]])
    line = np.concatenate([g.lerp(p, c, np.linspace(0., 1., 24)[:, None]) for p, c in zip(line, line[1:])])
    run = np.array([np.linalg.norm(line - p, axis=1).min() for p in v[:, [0, 2]]])
    run[v[:, 1] > w.spine(v[:, 2])[:, 1]] = 9.            # in front only
    return g.step(collar[0] + .035, collar[0], np.minimum(near, run))


def _held_places(w, v, held, sleeve, mean, rounds, waist, fixed):
    """What stays besides the edges: the cloth over the neck, all below the sash and round the fixed places."""
    b = w.body
    under = b.tree(b.sound()).nearest(v)[2]                        # over the neck, which no garment may move, the cloth stays
    neck = np.maximum(b.neck, b.head)[b.tri[b.sound()][under]].max(axis=1)
    near = g.step(.30, .55, neck)
    for _ in range(rounds):
        near = np.maximum(near, mean(near[:, None])[:, 0])
    held = np.maximum(held, near)
    if waist:
        held = np.maximum(held, g.step(waist + .018, waist - .006, v[:, 2]) * (1. - sleeve))
    for *p, r in fixed:
        held = np.maximum(held, g.step(r, .5 * r, np.linalg.norm(v - np.array(p), axis=1)))
    return held


def _folds(v, tri):
    """Pairs of points across every edge, which keep a fold round, and how far apart they were cut."""
    a = np.concatenate((tri[:, [0, 1, 2]], tri[:, [1, 2, 0]], tri[:, [2, 0, 1]]))
    code = np.sort(a[:, :2], axis=1) @ np.array([1, 1 << 32])
    order = np.argsort(code, kind='stable')
    same = np.flatnonzero(code[order][1:] == code[order][:-1])
    f = np.stack((a[order][same, 2], a[order][same + 1, 2]), axis=1)
    return f, np.linalg.norm(v[f[:, 0]] - v[f[:, 1]], axis=1)


def hang(w, on, arm=((0., .058), (.10, .052), (.26, .043), (.52, .036)), sink=.006, top=.014, ample=(1.05, 1.0), sleeve_ample=(1., 1.), hold=.045, collar=None, waist=None, band=None, cuff=.012, seconds=1.6,
         stiff=3e-7, bend=2.0, pull=9.8, pose='stance', ease=6, seed=5, fixed=(), below=.004, leave=None):
    """Let a cut garment hang by its own weight instead of standing round the old sculpted sleeve.

    The cloth keeps the lengths it was cut with. It falls in the pose over a slimmer form of the wearer, held at the collar, at the
    lower edge under the sash and at the ends of the sleeves. What the form does not fill turns into folds, and they start where
    the cloth is held.
    arm: [metres down the arm from the shoulder joint, radius of the form] rows. sink, top: how far the form lies inside the cut
    garment on the trunk and on top of the shoulders. ample: how much wider and longer the cloth of the trunk is than cut,
    sleeve_ample: the same for the sleeves, round the arm and along it. Below 1 an old sleeve that is far too wide is taken in.
    hold: metres from a held edge in which it becomes free. collar: [width, [x, z], [x, z], ...], a band that will be sewn round
    the neck and on to these places in front: the cloth below it stays as it was cut. waist: height of the upper edge of a sash, which holds all below it. band: share of its width to which a band gathers the end of a sleeve,
    None leaves the ends free. cuff: metres from the end that lie flat under a band or a turned cuff. stiff, bend: how much the cloth gives, and how it resists a fold. ease: rounds of smoothing at the end.
    fixed: [x, y, z, radius], bind pose, places that stay. below: how deep under it the old sculpt lies that stays; more for quilted cloth.
    leave: metres down the arm from which nothing of the old figure is taken away, because one looks into the sleeve. It goes in instead.
    """
    from costume_shell import _arm
    b, made = w.body, w.shells[on]
    v, tri, table = made['v'], made['tri'], g.dense(made['w'])
    x = b.move(v, table, pose)
    e = g.edges_of(tri)
    s, turn, _ = _arm(w, v)
    sleeve = g.step(.35, .75, table @ b.reach)
    rest = _cut_lengths(b, v, e, sleeve, ample, sleeve_ample)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    mean = lambda a: np.stack([np.bincount(e[:, 0], a[e[:, 1], k], len(a)) + np.bincount(e[:, 1], a[e[:, 0], k], len(a)) for k in range(a.shape[1])], axis=1) / count
    form = _slim_form(w, v, x, tri, sleeve, mean, np.array(arm), sink, top, max(4, int(30 * (.0125 / np.median(rest)) ** 2)), pose)
    goal, held = _held_edges(w, made, x, s, e, hold, collar, band, cuff)
    held = _held_places(w, v, held, sleeve, mean, int(3 * (.0125 / np.median(rest)) ** 2) + 1, waist, fixed)
    f, wide = _folds(v, tri)
    links, size, give = np.concatenate((e, f)), np.concatenate((rest, wide * min(1.01, sleeve_ample[0] + .02))), np.concatenate((np.full(len(e), stiff), np.full(len(f), 2e-4 / bend)))
    free = _free(held)
    skin = g.Skin(form, tri)
    q = _solve(w, x, goal, held, form, tri, links, size, give, len(e), seconds, pull, seed, skin)
    for _ in range(ease):
        q += (.5 * free)[:, None] * (mean(q) - q)
    q = _apart_from(q, skin, free)
    move = b.unpose(q, table, pose) - v
    _clear_below(w, made, move, tri, below, leave)
    _follow(w, on, move)
    long = np.linalg.norm(q[e[:, 1]] - q[e[:, 0]], axis=1) / rest
    print(f'HANG {on}: {len(v)} points, moved by {1000. * np.median(np.linalg.norm(q - x, axis=1)):.0f} mm, at most {1000. * np.linalg.norm(q - x, axis=1).max():.0f}. '
          f'Length kept to {100. * abs(np.median(long) - 1.):.1f} %, worst hundredth {100. * (np.quantile(long, .99) - 1.):.0f} %', flush=True)


def _clear_below(w, made, move, tri, gap, leave=None, rim=.03, collar=.05, proud=.014):
    """Take away the old sculpt that the garment hid while it stood out, before the garment sinks in. Along its edges the sculpt stays and
    goes in with it. collar: metres that stay along the neck and the opening, where one looks in."""
    b = w.body
    edges, bare = made['loops'], _bare(w)
    top = max(edges, key=lambda q: np.ptp(made['v'][q, 2]))
    co, _, face, off = made['skin'].nearest(b.v)
    under = (off < proud) & (off > -.09) & ~b.head & (b.neck < .55)
    far, near = np.full((2, len(b.v)), 9.)
    away = lambda q: [np.linalg.norm(made['v'][q] - p, axis=1).min() for p in co[under]]
    near[under] = away(top)
    far[under] = np.min([away(q) for q in edges if q is not top] + [near[under] + rim - collar], axis=0)
    inside = np.zeros(len(b.v), bool)
    if leave is not None:
        from costume_shell import _arm
        inside = (b.arm > .28) & (_arm(w, b.v)[0] > leave)
    b.gone |= (under & (far > rim) & ~inside)[b.tri].all(axis=1)
    stays = np.zeros(len(b.v), bool)
    stays[b.tri[~b.gone]] = True
    may = under & stays & ~bare & (near > collar)                 # neither skin nor what lies behind a collar moves
    beside = may & (off > -.012)
    v = b.v.copy()
    v[beside] += move[tri[face[beside]]].mean(axis=1)
    now = g.Skin(made['v'] + move, tri)                           # nothing of it may stand through the garment where it lies now
    at, n, _, high = now.nearest(v)
    out = (may | under & stays & ~bare & (near > .014)) & (high > -gap) & (high < .05) & ((off < .5 * gap) | inside)
    v[out] = g.lerp(v[out], at[out] - n[out] * gap, .96)                # not quite, or whole triangles would meet in one point
    if hasattr(w, 'combed'):                                      # between hair_off() and hair_on(), which goes back to this form
        hair = w.foot | w.hair
        v[hair] = b.v[hair]
        w.combed = w.combed + v - b.v
    b.reshape(v)


def _bare(w):
    """Which points of the sculpt are skin."""
    import costume_layers
    if not hasattr(w, 'skin_points'):
        w.skin_points = w.bare if hasattr(w, 'bare') else costume_layers._painted(w)[0] > .3
    return w.skin_points


def _free(held):
    return np.where(held > .98, 0., 1. - held)


def _solve(w, x, goal, held, form, tri, links, size, give, edges, seconds, pull, seed, skin):
    """Where the cloth comes to rest: every length is set right in turn, many small steps a second. Kept by the content of what goes in."""
    import hashlib
    key = hashlib.sha1(repr((seconds, pull, seed, edges, 3)).encode())
    for a in (x, goal, held, form, tri, links, size, give):
        key.update(np.round(np.asarray(a, 'd'), 6).tobytes())
    path = g.CACHE / f'{w.p.i:02d}_hang_{key.hexdigest()[:16]}.npy'
    if path.is_file():
        return np.load(path)
    groups, free = _apart(links, len(x)), _free(held)
    lift, q, old = free[links], x.copy(), x.copy()
    steps, h = int(seconds * 480), 1. / 480.
    rng = np.random.default_rng(seed)
    q += (rng.normal(size=q.shape) * 4e-4 * free[:, None])
    for k in range(steps):
        speed = (q - old) * (.988 if k < .7 * steps else .96)
        old = q.copy()
        q = q + np.clip(speed, -.004, .004) * free[:, None]
        q[:, 2] -= pull * h * h * free
        ramp = min(1., k / (.25 * steps))
        for g_ in groups:
            i, j = links[g_, 0], links[g_, 1]
            d = q[j] - q[i]
            l = np.sqrt((d * d).sum(axis=1)) + 1e-12
            wi, wj = lift[g_, 0], lift[g_, 1]
            much = (l - size[g_]) / (l * (wi + wj + give[g_] / (h * h) + 1e-9))
            much = np.where(g_ >= edges, np.minimum(much, 0.), much)          # a fold may not get sharper, flat cloth is not pushed
            q[i] += d * (much * wi)[:, None]
            q[j] -= d * (much * wj)[:, None]
        q += ((x + ramp * (goal - x)) - q) * (held * .5)[:, None]
        if k % 8 == 0:
            co, m, _, off = skin.nearest(q)
            hit = (off < .004) & (off > -.06)
        push = np.where(hit, np.maximum(.0015 - g.dot(q - co, m), 0.), 0.)
        q += m * (push * free)[:, None]
        slide = hit & (push > 0.)
        old[slide] += .35 * (q - old)[slide]                                  # it does not slide freely over what is below
    q[free == 0.] = goal[free == 0.]
    if not np.isfinite(q).all() or np.linalg.norm(q - x, axis=1).max() > .4:
        raise ValueError('The cloth blew up')
    g.CACHE.mkdir(parents=True, exist_ok=True)
    np.save(path, q)
    return q


def _flat(x, e, where, rounds=25):
    count, q = np.maximum(np.bincount(e.ravel(), minlength=len(x)), 1)[:, None], x.copy()
    n = lambda a: np.stack([np.bincount(e[:, 0], a[e[:, 1], k], len(a)) + np.bincount(e[:, 1], a[e[:, 0], k], len(a)) for k in range(3)], axis=1) / count
    rim = np.bincount(e.ravel(), minlength=len(x)) < 5
    for k in range(rounds):
        for much in (.5, -.52):                                   # evens the relief and keeps the width
            q[where & ~rim] += much * (n(q) - q)[where & ~rim]
    return q


def _apart_from(q, skin, free, gap=.0015):
    co, m, _, off = skin.nearest(q)
    low = (off < gap) & (off > -.05)
    return q + m * (np.where(low, gap - off, 0.) * free)[:, None]


def _apart(links, count):
    """Links in groups that share no point, so that each group can be solved at once."""
    left, out = np.arange(len(links)), []
    while len(left):
        first = np.full(count, len(links))
        take = np.zeros(len(left), bool)
        busy = np.zeros(count, bool)
        for _ in range(6):                                        # rounds of picking the lowest free link at each point
            open_ = ~take & ~busy[links[left]].any(axis=1)
            if not open_.any():
                break
            first[:] = len(links)
            np.minimum.at(first, links[left[open_]].ravel(), np.repeat(left[open_], 2))
            won = open_ & (first[links[left]] == left[:, None]).all(axis=1)
            take |= won
            busy[links[left[won]].ravel()] = True
        out.append(left[take])
        left = left[~take]
    return out


def _follow(w, on, move):
    """Move a finished shell by bind-pose steps, with its rim, its stitches and all that later steps measure on it."""
    b, made, piece = w.body, w.shells[on], w.shells[on]['piece']
    v, tri = made['v'], made['tri']
    skin, n = g.Skin(v.copy(), tri), b.vertex_normals(v, tri)
    n2 = b.vertex_normals(v + move, tri)
    turned = lambda k: _turn(n[k], n2[k])
    own = made['owner']
    off = piece.v - v[own]
    new = v[own] + move[own] + np.einsum('nij,nj->ni', turned(own), off)
    for other in w.pieces:                                        # threads
        if other is not piece and other.name.startswith(on):
            co, _, face, _ = skin.nearest(other.v)
            k = tri[face][np.arange(len(face)), np.argmin(np.linalg.norm(v[tri[face]] - co[:, None], axis=2), axis=1)]
            other.v = v[k] + move[k] + np.einsum('nij,nj->ni', turned(k), other.v - v[k])
            if other.near is not None:
                other.near = other.v.copy()
    n3 = b.vertex_normals(new[:len(v)], tri)
    inside, base, thick = g.Skin(new[:len(v)], tri), len(v), made['thick']
    for q in made['loops']:                                       # the turned edge, made as shell() makes it
        m, p = len(q), new[q]
        if base + 3 * m > len(new):
            break
        away = g.unit(np.cross(np.roll(p, -1, 0) - np.roll(p, 1, 0), n3[q]))
        near, out, _, _ = inside.nearest(p - away * .013)
        near = g.lerp(near, p - away * .013, .03)                 # two of them never in one place
        new[base:base + 3 * m] = np.concatenate((p + away * thick * .45 - n3[q] * thick * .5, p - n3[q] * thick, near - out * (thick + .003)))
        base += 3 * m
    piece.v = new
    if piece.near is not None and len(piece.near) == len(new):
        piece.near = new.copy()
    v += move
    made.update(n=n2, skin=g.Skin(v, tri, made['w']))
    b.trees.clear()


def _turn(a, c):
    """The smallest turn that brings each unit vector a to c."""
    k = np.cross(a, c)
    s = g.dot(a, c)
    m = np.zeros((len(a), 3, 3))
    m[:, 0, 1], m[:, 0, 2], m[:, 1, 0], m[:, 1, 2], m[:, 2, 0], m[:, 2, 1] = -k[:, 2], k[:, 1], k[:, 2], -k[:, 0], -k[:, 1], k[:, 0]
    return np.eye(3) + m + np.einsum('nij,njk->nik', m, m) / np.maximum(1. + s, .05)[:, None, None]


def bind_band(w, band, sleeve, on, snug=.93, gap=.0030, open_=.062, high=.045, rows=(7, 12), pose='stance'):
    """Tie a sewn arm band round both cloths it holds, so that neither comes out over its edges.

    Every ring of the band becomes a plain oval. In the pose the hanging sleeve and the robe are drawn in under it: they lie `gap`
    inside the band and open again beside it, by `high` metres over `open_`. The deeper a fold stood out, the closer it still lies
    to the outside, so folds keep their order. snug: size of the band against the outline it was measured on. rows: rows of the
    sleeve up to the first are drawn in whole, those behind the second hang free.
    """
    import costume_robe
    b = w.body
    ring, arm, robe = w.named(band)[0], w.named(sleeve)[0], w.shells[on]
    m, cols, _ = ring.notes['ring']
    size, table = m * cols, g.dense(ring.w)
    x = b.move(ring.v, table, pose)
    face, back = x[:size].reshape(m, cols, 3), x[size:2 * size].reshape(m, cols, 3)
    p, thick = (face + back) / 2., np.median(np.linalg.norm(face - back, axis=2))
    c = p.mean(axis=1)
    along = g.unit(c[-1] - c[0])
    middle = c.mean(axis=0)
    up = g.unit(np.array([0., 0., 1.]) - along * along[2])
    side = np.cross(along, up)
    split = lambda q: ((q - middle) @ along, np.arctan2((q - middle) @ side, (q - middle) @ up), np.hypot((q - middle) @ side, (q - middle) @ up))
    basis = lambda a: np.stack([np.ones(np.shape(a)), np.cos(a), np.sin(a), np.cos(2. * a), np.sin(2. * a)], axis=-1)
    at, turn, far = split(p.reshape(-1, 3))
    half = .5 * np.ptp(at.reshape(m, cols).mean(axis=1))
    # One oval for all rings, a little wider towards one edge if the arm is.
    k = basis(turn)
    fit = np.linalg.lstsq(np.concatenate((k, k[:, :1] * at[:, None]), axis=1), far, rcond=None)[0]
    lean = np.clip(fit[5], -.25, .25)
    size_ = lambda a, t: (basis(a) @ fit[:5] + lean * np.clip(t, -half, half)) * snug
    new = middle + at[:, None] * along + size_(turn, at)[:, None] * (np.sin(turn)[:, None] * side + np.cos(turn)[:, None] * up)
    new = new.reshape(m, cols, 3)
    made = g.ring_sheet(band, ring.tile, new, np.zeros((size, 4)), thick, hem=.0005)
    if len(made.v) != len(ring.v):
        raise ValueError(f'{band}: {len(ring.v)} points, the new one has {len(made.v)}')
    ring.v = b.unpose(made.v, table, pose)
    for j, a in enumerate((.95, m - 1.95)):
        line = [q for q in w.pieces if q.name == f'{band} line {j + 1}']
        if line:
            two = costume_robe._ring_band('', line[0].tile, new, np.repeat(table[None, :cols], m, 0), a + np.linspace(-.42, .42, 3), .0022, '000000', 0)
            line[0].v = b.unpose(two.v, g.dense(line[0].w), pose)

    def held(q, inner, slack=0.):
        """Points of a cloth drawn in under the band. inner: how much of the step each takes."""
        t, a, r = split(q)
        d = np.maximum(abs(t) - half, 0.)
        most = np.maximum(size_(a, t) - thick * .5 - gap - slack + high * (np.clip(d / open_, 0., 1.) ** 1.35), .006)
        k = r / most
        goal = np.where(k > .80, .80 + .20 * (1. - np.exp(-(np.maximum(k, .80) - .80) / .20)), k) * most
        goal = np.maximum(goal, .94 * most * g.step(.022, .004, d))                    # and it fills the band
        inner = inner * g.step(open_ * 1.5, open_, d)
        return q + (np.sin(a)[:, None] * side + np.cos(a)[:, None] * up) * ((goal - r) * inner)[:, None]

    n, around, _ = arm.notes['ring']
    ties = g.dense(arm.w)
    y = b.move(arm.v, ties, pose)
    total = n * around
    row = np.r_[np.repeat(np.arange(n), around), np.repeat(np.arange(n), around), np.zeros(around), np.full(around, n - 1)]
    lining = np.r_[np.zeros(total), np.ones(total), np.zeros(2 * around)] * np.median(np.linalg.norm(y[:total] - y[total:2 * total], axis=1))
    y2 = held(y, g.step(rows[1], rows[0], row), lining)
    arm.v = b.unpose(y2, ties, pose)
    if arm.near is not None:
        arm.near = arm.v.copy()
    v, t = robe['v'], g.dense(robe['w'])
    z = b.move(v, t, pose)
    near = np.linalg.norm(z - middle, axis=1) < 2.2 * float(size_(turn, 0. * at).max())
    near &= (v[:, 0] > 0.) == (b.unpose(middle[None], table[:1], pose)[0, 0] > 0.)
    own = g.step(.3, .6, t @ b.reach) * near
    z2 = held(z, own)
    _follow(w, on, b.unpose(z2, t, pose) - v)
    print(f'BIND BAND {band}: ring moved by at most {1000. * np.linalg.norm(new - p, axis=2).max():.0f} mm, {200. * np.pi * size_(turn, at).mean():.0f} cm round. '
          f'Sleeve drawn in by at most {1000. * np.linalg.norm(y2 - y, axis=1).max():.0f} mm, robe by {1000. * np.linalg.norm(z2 - z, axis=1).max():.0f}', flush=True)


def round_mouth(w, sleeve, trims, rows=11, fade=5, room=.0085, higher=.001, rounds=900, soft=10, sink=0., pose='stance'):
    """Open the tight folds at the mouth of a hanging sleeve until cloth, facing and woven edge have room round them, and lay both
    trims again on that same surface. Where a fold was tighter than they are thick, the one came through the other.

    trims: {end of the name: [metres from the mouth, width, height above the sleeve]}, as hanging_sleeve makes them. rows: rows from the
    mouth that may move, the first `fade` of them only partly. room: how tight a fold may be, metres. soft: rounds that take the corners out of the outline first. higher: added to the heights. sink: how much deeper the cloth
    lies where a trim covers it, as if that were sewn in. In a fold the coarser trim cuts the corner, and the cloth stood out of it.
    """
    from costume_robe import _ring_band
    b, piece = w.body, w.named(sleeve)[0]
    n, cols, _ = piece.notes['ring']
    size, table = n * cols, g.dense(piece.w)
    x = b.move(piece.v, table, pose)
    face, back = x[:size].reshape(n, cols, 3), x[size:2 * size].reshape(n, cols, 3)
    q, thick = (face + back) / 2., np.median(np.linalg.norm(face - back, axis=2))
    free = g.step(n - 1 - rows, n - 1 - rows + fade, np.arange(n))
    ring = lambda a, k: np.roll(a, k, axis=1)

    def side(p):
        longer = np.concatenate((p, 2. * p[-1:] - p[-2:-1]))
        m = g.unit(np.cross(ring(longer, -1) - ring(longer, 1), np.gradient(longer, axis=0)))[:n]
        return m * np.sign(np.median(g.dot(m, face - back)))

    def tight(p, m):
        """Points whose neighbours would change places at the height `room` on either side."""
        bad = np.zeros((n, cols), bool)
        for s in (room, -room):
            o = p + m * s
            for k in (1, -1):
                bad |= g.dot(ring(o, k) - o, ring(p, k) - p) < .12 * g.dot(ring(p, k) - p, ring(p, k) - p)
            d, f = np.diff(o, axis=0), np.diff(p, axis=0)
            low = g.dot(d, f) < .12 * g.dot(f, f)
            bad[1:] |= low
            bad[:-1] |= low
        return bad & (free > 0.)[:, None]

    start, before = q.copy(), None
    top = .1 + .9 * g.step(5., 16., np.abs(np.arange(cols) - cols // 2))      # where it lies on the arm it stays as wide as it is
    for _ in range(soft):
        for much in (.5, -.51):
            q = q + (much * free[:, None] * top)[..., None] * (.5 * (ring(q, 1) + ring(q, -1)) - q)
    for turn in range(rounds):
        m = side(q)
        bad = tight(q, m)
        before = int(bad.sum()) if before is None else before
        if not bad.any():
            break
        k = bad.astype(float)
        for _ in range(2 + turn // 120):
            k = np.maximum(k, .8 * np.maximum(np.maximum(ring(k, 1), ring(k, -1)), np.maximum(np.r_[k[1:], k[-1:]], np.r_[k[:1], k[:-1]])))
        even = .5 * (ring(q, 1) + ring(q, -1))
        even[:-1] = .7 * even[:-1] + .15 * (np.r_[q[:1], q[:-2]] + q[1:])
        q = q + (.6 * k * free[:, None] * top)[..., None] * (even - q)
    m = side(q)
    left = int(tight(q, m).sum())
    half = (np.linalg.norm(face - back, axis=2) / 2.)
    half = g.lerp(half, thick * .5, free[:, None])
    way = g.unit(g.lerp(g.unit(face - back), m, free[:, None, None]))
    run = g.lengths(q[:, cols // 2])
    covered = max(far + wide for far, wide, _ in trims.values())
    deep = sink * g.step(run[-1] - covered + .002, run[-1] - covered + .010, run)
    face, back = q + way * (half - deep[:, None])[..., None], q - way * half[..., None]
    lip = q[-1] + g.unit(q[-1] - q[-2]) * thick * .45
    new = np.concatenate((face.reshape(-1, 3), back.reshape(-1, 3), x[2 * size:2 * size + cols], lip))
    piece.v = b.unpose(new, table, pose)
    if piece.near is not None:
        piece.near = piece.v.copy()
    run = g.lengths(q[:, cols // 2])
    for end, (far, wide, lift) in trims.items():
        one = w.named(f'{sleeve} {end}')[0]
        at = np.interp(run[-1] - far - np.linspace(wide, 0., 4), run, np.arange(n))
        made = _ring_band(end, one.tile, q, table[:size].reshape(n, cols, -1), at, thick * .5 + lift + higher, '000000', 0)
        if len(made.v) != len(one.v):
            raise ValueError(f'{one.name}: {len(one.v)} points, the new one has {len(made.v)}')
        one.v = b.unpose(made.v, g.dense(one.w), pose)
    print(f'ROUND MOUTH {sleeve}: {before} points in tight folds, {left} left after {turn} rounds, moved by at most {1000. * np.linalg.norm(q - start, axis=2).max():.0f} mm', flush=True)


def gathers(w, name, **settings):
    """Folds that start under the sash and die out on the way down, see pulled_folds() of the caravan escort. Cloth that goes all the way
    round comes back from there with its lining outside, so its two sides change places again."""
    import core
    core.hook(16, 'costume').pulled_folds(w, [name], **settings)
    piece = w.named(name)[0]
    rows, cols, _ = piece.notes['grid']
    size = rows * cols
    way = (piece.near[:size] - w.spine(piece.near[:size, 2])) * [1., 1., 0.]
    if np.mean(g.dot(piece.v[:size] - piece.near[:size], g.unit(way))) < 0.:
        piece.v[:size], piece.v[size:2 * size] = piece.v[size:2 * size].copy(), piece.v[:size].copy()
        quad = piece.faces[:, 3] >= 0
        piece.faces[quad], piece.uv[quad] = piece.faces[quad][:, [0, 3, 2, 1]], piece.uv[quad][:, [0, 3, 2, 1]]
        print(f'GATHERS {name}: both sides changed back', flush=True)


def clear_lining(w, sleeve, hidden=10, rows=22, near=.0125, pose='stance'):
    """Take out the faces of a sleeve's lining that lie outside its outer cloth. In a fold tighter than the sleeve is thick the inner
    side has no room and comes out in stripes. The cloth itself stays as it is.

    hidden: up to this row nobody sees the lining through the mouth, and all of it goes. rows: as far down as that single faces go.
    near: from the back of a sound piece of lining the outer cloth is not further away than this, metres.
    """
    b, piece = w.body, w.named(sleeve)[0]
    m, cols, _ = piece.notes['ring']
    size = m * cols
    x, f = b.move(piece.v, g.dense(piece.w), pose), np.asarray(piece.faces)
    known = np.where(f < 0, f[:, :1], f)
    outer = f[(known < size).all(axis=1)]
    skin = g.Skin(x, np.concatenate((outer[:, :3], outer[outer[:, 3] >= 0][:, [0, 2, 3]])))
    ids = np.flatnonzero(((known >= size) & (known < 2 * size)).all(axis=1) & ((known - size) // cols < rows).all(axis=1))
    q = x[known[ids]]
    n = g.unit(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]))                              # into the sleeve
    bad = np.zeros(len(ids), bool)
    for u, v in ((.5, .5), (.2, .2), (.8, .2), (.2, .8), (.8, .8)):
        p = (q[:, 0] * (1 - u) + q[:, 1] * u) * (1 - v) + (q[:, 3] * (1 - u) + q[:, 2] * u) * v
        hit, way = skin.ray(p + n * .0004, -n, near)
        bad |= ~np.isfinite(hit[:, 0]) | (g.dot(np.nan_to_num(way), n) > 0.)                # no cloth outside it, or its back
    bad |= ((known[ids] - size) // cols <= hidden).all(axis=1)
    keep = np.ones(len(f), bool)
    keep[ids[bad]] = False
    piece.faces, piece.uv = f[keep], np.asarray(piece.uv)[keep]
    print(f'CLEAR LINING {sleeve}: {int(bad.sum())} of {len(ids)} faces of the lining taken out above row {rows}', flush=True)


def soft_seams(w, on, reach=.07, sharp=24., pose='stance'):
    """Ease the cloth round both armholes after hang(), where it crowds into the armpit. The seams are sewn on it afterwards.

    reach: metres from the seam in which cloth may move. sharp: degrees between neighbours above which a fold is evened out.
    """
    from costume_shell import _sleeve
    import core
    b, made = w.body, w.shells[on]
    v, tri = made['v'], made['tri']
    along, e = _sleeve(w, v, tri), g.edges_of(tri)
    seam = v[np.unique(e[(along[e[:, 0]] > 0.) != (along[e[:, 1]] > 0.)])]
    free = g.step(reach, .6 * reach, np.array([np.linalg.norm(seam - p, axis=1).min() for p in v]))
    free[np.concatenate(made['loops'])] = 0.
    table = g.dense(made['w'])
    x = b.move(v, table, pose)
    y = core.hook(13, 'costume')._dull(b, x, tri, free, sharp, passes=160)
    _follow(w, on, b.unpose(y, table, pose) - v)
    print(f'SOFT SEAMS {on}: {int((np.linalg.norm(y - x, axis=1) > .001).sum())} points eased, by at most {1000. * np.linalg.norm(y - x, axis=1).max():.0f} mm', flush=True)


def hug_sash(w, sash, pieces, low, high, gap=.0015):
    """Bend the upper part of a strap that holds something at the belt in until it lies on the sash. Ring and load stay as they hang: they
    touch, and where they part the rig binds one half to the sash and the other to the thigh.

    pieces: the strap and what sits on it, names as in the catalog. low, high: heights between which it bends.
    """
    import core
    import strip
    gear, band = w.ctx.gear, w.named(sash)[0]
    rows, cols, _ = band.notes['ring']
    q = g.grid_faces(rows, cols, closed=True)
    skin = g.Skin(band.v[:rows * cols], np.concatenate((q[:, :3], q[:, [0, 2, 3]])))
    v, mine = core.vertices(gear), strip.pick(w.ctx, pieces)
    p = v[mine]
    middle = p.mean(axis=0)
    way = g.unit((w.spine(middle[2:3])[0] - middle) * [1., 1., 0.])
    share = g.step(low, high, p[:, 2])
    hit, _ = skin.ray(p, np.tile(way, (len(p), 1)), .06)
    room = (g.dot(hit - p, way) - gap) / np.maximum(share, 1e-3)
    much = np.nanmin(room[share > .1])
    if not 0. < much < .04:
        raise ValueError(f'{pieces[0]} is {1000. * much:.1f} mm from {sash}')
    v[mine] += (much * share)[:, None] * way
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'HUG SASH {pieces[0]}: its upper end {1000. * much:.1f} mm in, on {sash}', flush=True)


def sew_edge(w, sleeve, trims, reach=.012, pose='stance'):
    """Sew the facing of a hanging sleeve and its woven edge down along the mouth. The cloth lies deeper under them, see round_mouth(), and
    where they ended one looked between the two.

    trims: as in round_mouth(), the wide one first. reach: metres from the mouth over which they come down. The first one goes round the edge.
    """
    b, piece = w.body, w.named(sleeve)[0]
    m, cols, _ = piece.notes['ring']
    size, table = m * cols, g.dense(piece.w)
    x = b.move(piece.v, table, pose)
    face, back = x[:size].reshape(m, cols, 3), x[size:2 * size].reshape(m, cols, 3)
    out, run, c = g.unit(face - back), g.lengths(((face + back) / 2.)[:, cols // 2]), np.arange(cols)
    along = g.unit(face[-1] - face[-2])
    for k, (end, (far, wide, _)) in enumerate(trims.items()):
        one = w.named(f'{sleeve} {end}')[0]
        n, _, _ = one.notes['ring']
        off = run[-1] - far - np.linspace(wide, 0., n)
        at = np.interp(off, run, np.arange(m))
        base, up, s = g.resample(face, at, c), g.unit(g.resample(out, at, c)), run[-1] - off
        ties = g.dense(one.w)
        old = b.move(one.v, ties, pose)
        thick = np.median(np.linalg.norm(old[:n * cols] - old[n * cols:2 * n * cols], axis=1))
        p = (old[:n * cols] + old[n * cols:2 * n * cols]).reshape(n, cols, 3) / 2.
        high = g.dot(p - base, up)
        low = thick * .5 + .0014 + .0018 * k
        height = np.minimum(high, low + (np.maximum(high - low, 0.)) * g.step(0., reach, s)[:, None])
        q = base + up * height[..., None]
        if not k:                                                 # round the edge, on to the lip
            q[-1] += along * .0030 - up[-1] * .0010
        made = g.ring_sheet(one.name, one.tile, q, np.zeros((n * cols, 4)), thick, inner=True)
        one.v = b.unpose(made.v, ties, pose)
        print(f'SEW EDGE {one.name}: along the mouth {1000. * np.median(high[-1]):.1f} mm off the cloth, now {1000. * np.median(height[-1]):.1f}', flush=True)


def _means(tri, count):
    """A function that gives the middle of the neighbours of every point, for many calls on one mesh."""
    e = g.edges_of(tri)
    many = np.maximum(np.bincount(e.ravel(), minlength=count), 1)
    ends, others = np.concatenate((e[:, 0], e[:, 1])), np.concatenate((e[:, 1], e[:, 0]))

    def mean(a):
        if a.ndim == 1:
            return np.bincount(ends, a[others], count) / many
        return np.stack([np.bincount(ends, a[others, k], count) / many for k in range(a.shape[1])], axis=1)
    return mean


def unfold(w, on, waist, thread=None, least=.15, edge=(.012, .03), rounds=160, strong=False, pose='stance'):
    """Lay cloth flat again where hang() crowded it until small layers turned over. One saw their backs there, as black specks, as holes
    along the armholes and as a flap. Only these places and what lies next to them move.

    waist: height in the pose above which this is done, for over a sash cloth may hang in a fold. thread: colour of the armhole stitches,
    sewn afterwards. least: how far a face has to look the way the smooth surface does: 1 is along with it, below 0 it is folded over.
    edge: metres from the edges in which cloth stays. strong: pull a fold that stays after 30 rounds out from a wider ring round it.
    """
    b, made = w.body, w.shells[on]
    tri = made['tri']
    mean = _means(tri, len(made['v']))
    rim = made['v'][np.concatenate(made['loops'])]
    free = g.step(*edge, np.array([np.linalg.norm(rim - p, axis=1).min() for p in made['v']]))
    way = lambda q: g.unit(np.cross(q[tri[:, 1]] - q[tri[:, 0]], q[tri[:, 2]] - q[tri[:, 0]]))

    def smooth(x):
        s = x.copy()
        for _ in range(60):
            s += .6 * (mean(s) - s)
        return way(s)

    def lay():
        table = g.dense(made['w'])
        x = b.move(made['v'], table, pose)
        old, may = x.copy(), free * (x[:, 2] > waist)
        seen = (may[tri] > .3).any(axis=1)
        first = None
        for k in range(rounds):
            if k % 10 == 0:
                right = smooth(x)
            bad = (g.dot(way(x), right) < least) & seen
            first = int(bad.sum()) if first is None else first
            if not bad.any():
                break
            near = np.zeros(len(x))
            near[tri[bad]] = 1.
            hard = strong and k >= 30
            for _ in range(7 if hard else 3 + k // 12):
                near = np.maximum(near, 1.2 * mean(near)).clip(0., 1.)
            for _ in range(60 if hard else 3 + k // 20):
                x += (.6 * near * may)[:, None] * (mean(x) - x)
        _follow(w, on, b.unpose(x, table, pose) - made['v'])
        return first, int(((g.dot(way(x), smooth(x)) < least) & seen).sum()), 1000. * np.linalg.norm(x - old, axis=1).max()

    first, left, far = lay()
    if thread:
        w.pieces = [p for p in w.pieces if not p.name.startswith(f'{on} seam')]
        straight_armholes(w, on, passes=8)
        _, left, more = lay()
        far = max(far, more)
        straight_armholes(w, on, passes=1, thread=thread)
    print(f'UNFOLD {on}: {first} faces were turned over, {left} are left, moved by at most {far:.0f} mm', flush=True)


def thin_lining(w, sleeve, start=18, least=.10, near=.0125, pose='stance'):
    """Lay the lining of a hanging sleeve close to its cloth where a fold is tighter than both are thick. Taking it out there, as
    clear_lining() does higher up, leaves holes where one looks into the mouth.

    start: first row in which this is done. least: share of the distance between cloth and lining that is left in such a fold.
    """
    b, piece = w.body, w.named(sleeve)[0]
    m, cols, _ = piece.notes['ring']
    size, table = m * cols, g.dense(piece.w)
    x, f = b.move(piece.v, table, pose), np.asarray(piece.faces)
    known = np.where(f < 0, f[:, :1], f)
    outer = f[(known < size).all(axis=1)]
    lining = f[((known >= size) & (known < 2 * size)).all(axis=1) & (((known - size) // cols) >= start).all(axis=1)]
    skin = g.Skin(x[:size], np.concatenate((outer[:, :3], outer[outer[:, 3] >= 0][:, [0, 2, 3]])))
    cloth, share = x[:size].copy(), np.ones(size)
    apart, count = x[size:2 * size] - cloth, 0
    for turn in range(6):
        back = cloth + apart * share[:, None]
        q = back[lining - size]
        n = g.unit(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]))
        bad = np.zeros(len(lining), bool)
        for u, v in ((.5, .5), (.2, .2), (.8, .2), (.2, .8), (.8, .8)):
            p = (q[:, 0] * (1 - u) + q[:, 1] * u) * (1 - v) + (q[:, 3] * (1 - u) + q[:, 2] * u) * v
            hit, way = skin.ray(p + n * .0002, -n, near)
            bad |= ~np.isfinite(hit[:, 0]) | (g.dot(np.nan_to_num(way), n) > 0.)
        count = count or int(bad.sum())
        if not bad.any():
            break
        want = np.ones(size)
        want[np.unique(lining[bad] - size)] = least
        grid = want.reshape(m, cols)
        for _ in range(3):
            grid = np.minimum(grid, .5 + .5 * np.minimum(np.minimum(np.roll(grid, 1, 1), np.roll(grid, -1, 1)), np.minimum(np.r_[grid[1:], grid[-1:]], np.r_[grid[:1], grid[:-1]])))
        grid[-1] = 1.                                             # the lip of the mouth keeps its thickness
        share = np.minimum(share, grid.ravel())
    x[size:2 * size] = cloth + apart * share[:, None]
    piece.v = b.unpose(x, table, pose)
    print(f'THIN LINING {sleeve}: {count} faces lay outside the cloth, {int(bad.sum())} are left, {int((share < .99).sum())} points closer', flush=True)


def fresh_weave(w, on, pose='stance'):
    """Lay the weave out again on a garment as it hangs now, panel by panel, along the same grain. It had kept the scale of the cut: where
    hang() pressed or pulled the cloth, at the armholes above all, the fine folds of the map tilted and showed as pale and dark patches."""
    made, piece = w.shells[on], w.shells[on]['piece']
    tri = made['tri']
    count = len(tri)
    old = np.asarray(piece.uv)[:count, :3].copy()
    x = w.body.move(made['v'], g.dense(made['w']), pose)
    chart = _panels(tri, old)
    # Edges at which a panel is cut open, such as the seam along the underside of a sleeve.
    a = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [2, 0]]))
    c = np.concatenate((old[:, :2], old[:, 1:], old[:, [2, 0]]))
    own = np.tile(np.arange(count), 3)
    turn = a[:, 0] > a[:, 1]
    a[turn], c[turn] = a[turn][:, ::-1], c[turn][:, ::-1]
    order = np.lexsort((a[:, 0], a[:, 1]))
    a, c, own = a[order], c[order], own[order]
    same = np.flatnonzero((a[1:] == a[:-1]).all(axis=1))
    cut = a[same][(chart[own[same]] == chart[own[same + 1]]) & (abs(c[same + 1] - c[same]).max(axis=(1, 2)) > 1e-5)]
    # The way the warp runs on every triangle.
    e, f = x[tri[:, 1]] - x[tri[:, 0]], x[tri[:, 2]] - x[tri[:, 0]]
    p, q = old[:, 1] - old[:, 0], old[:, 2] - old[:, 0]
    flat = p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]
    down = g.unit((f * p[:, :1] - e * q[:, :1]) * np.sign(flat)[:, None])
    new = g.unfold(x, tri, chart, cut, down)
    for k in np.unique(chart):
        own = chart == k
        new[own] += old[own].mean(axis=(0, 1)) - new[own].mean(axis=(0, 1))
    piece.uv[:count] = new[:, [0, 1, 2, 2]]
    print(f'FRESH WEAVE {on}: {len(np.unique(chart))} panels, {len(cut)} edges cut open', flush=True)


def heal_robe(w, on, **settings):
    """The last small folds of the robe, laid out anew as on the florist's jacket, see heal() there."""
    import core
    core.hook(21, 'costume').heal(w, on, **settings)


def hang_free(w, names, much=.2, out=.03, high=.55, over=.6):
    """Let the back of a long skirt hang from the thighs and not from the shins, with a wider hem. A raised heel took the hem along, pushed
    it out behind and lifted it into a round bag.

    names: the layers and their frays, all in the same measure, or one would come through the other. much: share of the hold on the shins
    that stays. out: metres by which the hem is wider behind, so that the heel has room. high: metres above the ground where that begins.
    over: how gently front and back pass into each other, 1 is over the whole side.
    """
    b, first = w.body, w.named(names[0])[0]
    middle, floor = np.median(first.v, axis=0), first.v[:, 2].min()
    for piece in w.named(names):
        table = g.dense(piece.w)
        way = g.unit((piece.v - middle) * [1., 1., 0.])
        behind = g.step(-over, over, way[:, 1])
        for side in 'lr':
            shin = [k for k, n in enumerate(b.names) if n.startswith('calf') and n.endswith('_' + side)]
            less = (1. - much) * behind
            table[:, b.col['thigh_' + side]] += less * table[:, shin].sum(axis=1)
            table[:, shin] *= (1. - less)[:, None]
        piece.w = table
        piece.v = piece.v + way * (out * behind * np.clip((high - piece.v[:, 2]) / (high - floor), 0., 1.) ** 1.3)[:, None]
        if piece.near is not None:
            piece.near = piece.v[:len(piece.near)].copy()
    print(f'HANG FREE {", ".join(names)}: {much:.0%} of the hold on the shins stays behind, the hem is {1000. * out:.0f} mm wider there', flush=True)


def hang_low(w, names, knee=.45, hem=.4, top=.5, out=.065, high=.55, over=.6):
    """hang_free() for a robe that nearly reaches the ground: the hold on the shins falls towards the hem. With one hold for the whole height
    the cloth over a raised heel turned up and under as a ball.

    knee, hem: share of the hold on the shins that stays from `top` upwards, and at the hem. The others as in hang_free().
    """
    b, first = w.body, w.named(names[0])[0]
    middle, floor = np.median(first.v, axis=0), first.v[:, 2].min()
    for piece in w.named(names):
        table = g.dense(piece.w)
        way = g.unit((piece.v - middle) * [1., 1., 0.])
        behind = g.step(-over, over, way[:, 1])
        less = (1. - hem - (knee - hem) * np.clip((piece.v[:, 2] - floor) / (top - floor), 0., 1.)) * behind
        for side in 'lr':
            shin = [k for k, n in enumerate(b.names) if n.startswith('calf') and n.endswith('_' + side)]
            table[:, b.col['thigh_' + side]] += less * table[:, shin].sum(axis=1)
            table[:, shin] *= (1. - less)[:, None]
        piece.w = table
        piece.v = piece.v + way * (out * behind * np.clip((high - piece.v[:, 2]) / (high - floor), 0., 1.) ** 1.3)[:, None]
        if piece.near is not None:
            piece.near = piece.v[:len(piece.near)].copy()
    print(f'HANG LOW {", ".join(names)}: {knee:.0%} of the hold on the shins stays behind, {hem:.0%} at the hem, which is {1000. * out:.0f} mm wider there', flush=True)


def room_pleat(w, under, over, room=.007, columns=7, near=.05, pose='stance'):
    """Give the pleat in the rear slit of a robe room inside the pleat of the skirt under it. Both were cut along the same line, and in the steps
    in which the slit opens the side of the lower pleat stood before that of the robe, as a dark wedge that ended in the closed cloth.

    Each side of the lower pleat goes out as one, by what it lacks in this pose at its height, so that it lies `room` metres beside the middle of
    the upper one. near: metres of the skirt beside the slit over which that fades out. columns: points of one side of a pleat, see
    _fold() in costume_cloth.py. Call it when the hang of both is done.
    """
    b, low, top = w.body, w.named(under)[0], w.named(over)[0]
    x, table = b.move(low.v, low.w, pose), g.dense(low.w)

    def pleat(piece, x):
        """Its points by row, from one edge in and out to the other: the outer face of the cloth, then the inner one."""
        rows, cols, ring = piece.notes['grid']
        many = (len(x) - 2 * rows * cols - len(ring) + 2) // (4 * columns + 2)
        return x[len(x) - 4 * columns * many:].reshape(2, many, 2 * columns, 3)

    middle = pleat(top, b.move(top.v, top.w, pose)).mean(axis=0)
    middle = (middle[:, :columns] + middle[:, ::-1][:, :columns]) / 2.
    if abs(np.diff(middle[:, 0, 2])).max() > .10 or abs(np.diff(middle[:, 0, 0])).max() > .02:
        raise ValueError(f'{over}: these are not the points of its pleat')
    middle = middle[np.argsort(middle[:, 0, 2])]
    c, high, deep = middle.mean(axis=1), middle[:, 0, 2], np.ptp(middle[:, :, 1], axis=1) > .05       # a shallow pleat has no direction
    slope = np.interp(high, high[deep], [np.polyfit(q[:, 1], q[:, 0], 1)[0] for q in middle[deep]])
    at = lambda q, a: np.interp(q[..., 2], high, a)
    off = lambda q: q[..., 0] - at(q, c[:, 0]) - at(q, slope) * (q[..., 1] - at(q, c[:, 1]))
    mine, move, most = pleat(low, x), np.zeros(len(x)), []
    own = np.stack([table[:, [b.col[part + tail] for part in ('thigh_', 'calf_')]].sum(axis=1) for tail in 'lr'], axis=1)
    lean = (own[:, 0] - own[:, 1]) / np.maximum(own.sum(axis=1), 1e-9)      # 1 the left leg, -1 the right one, 0 at the bottom of the pleat
    behind = x[:, 1] > middle[:, :, 1].min() - .15
    for half in (slice(0, columns), slice(columns, None)):
        side = np.sign(off(mine[:, :, half]).mean() - off(mine).mean())
        rows = mine[:, :, half].mean(axis=(0, 2))
        walls = side * off(mine[:, :, half])
        rows[:, 0] = np.maximum(room - walls[:, :, slice(1, -2) if half.start == 0 else slice(2, -1)].min(axis=(0, 2)), 0.)
        rows = rows[np.argsort(rows[:, 2])]
        lack = np.convolve(np.pad(rows[:, 0], 1, mode='edge'), (.25, .5, .25), 'valid') * g.step(high[-1], high[-1] - .12, rows[:, 2])
        much = np.interp(x[:, 2], rows[:, 2], lack) * np.clip(4. * side * lean, 0., 1.) * g.step(near, .012, side * off(x)) * behind
        move += side * much
        most.append(1000. * much.max())
    low.v = b.unpose(x + move[:, None] * [1., 0., 0.], low.w, pose)
    if low.near is not None:
        low.near = low.v[:len(low.near)].copy()
    print(f'ROOM PLEAT {under}: its sides go out by at most {most[0]:.1f} and {most[1]:.1f} mm, for {1000. * room:.0f} mm beside the pleat of {over}', flush=True)


def plumb_case(w, group, gap=.002, drop=.035, thick=1.4):
    """Let the incense case hang plumb below its ring. hook_on() swung it out with its lid as one stiff piece, and its foot stood off the robe.
    It turns upright about its own middle, its back `gap` metres off the clothes, and `drop` metres lower, so that the two cords that
    hold it are seen between the ring and the case. The lid hangs upright from its own cord. Call it after hook_on().

    thick: how much thicker the cords get. Both are tubes of five rings of six points, and the first ring stays at the ring of the belt.
    They take the one weight of the case, or the rig stage would let them bend and part the case from its ring.
    """
    import core
    import strip
    b, gear = w.body, w.ctx.gear
    pick = lambda *names: strip.pick(w.ctx, [f'{group}/{n}' for n in names])
    v = core.vertices(gear)
    case, cords, lid, tie = pick('Incense case'), np.flatnonzero(pick('Case suspension')), pick('Hanging cap', 'Cap rim'), pick('Lid cord')
    if len(cords) != 60:
        raise ValueError(f'{w.p.i:02d}: the cords of the case have {len(cords)} points, not 60')

    def upright(q):
        """The turn that sets the long or the short axis of a round piece upright, whichever is nearer to it."""
        axes = np.linalg.eigh(np.cov((q - q.mean(axis=0)).T))[1].T
        a = axes[np.argmax(abs(axes[:, 2]))]
        a = a * np.sign(a[2])
        x = np.cross(a, (0., 0., 1.))
        k = np.array([[0., -x[2], x[1]], [x[2], 0., -x[0]], [-x[1], x[0], 0.]])
        return np.eye(3) + k + k @ k / (1. + a[2]), np.degrees(np.arccos(min(a[2], 1.)))

    eye, middle = v[pick('Sling ring')].mean(axis=0), v[case].mean(axis=0)
    way = g.unit((middle - eye) * [1., 1., 0.])
    side = np.cross((0., 0., 1.), way)
    turn, lean = upright(v[case])
    body = (v[pick('Incense case', 'Case ferrule')] - middle) @ turn.T
    wide, tall = np.linalg.norm(body[:, :2], axis=1).max(), abs(body[:, 2]).max()
    z, x = np.meshgrid(np.linspace(-tall, tall, 21), np.linspace(-.95, .95, 9) * wide, indexing='ij')
    at = eye + way * .4 + side * x.ravel()[:, None]
    at[:, 2] = middle[2] - drop + z.ravel()
    hit, _ = b.outer('trunk').ray(at, np.repeat(-way[None], len(at), axis=0), .6)
    far = np.nanmax((hit - eye) @ way + np.sqrt(wide ** 2 - x.ravel() ** 2)) + gap
    goal = eye + way * far
    goal[2] = middle[2] - drop
    out = v.copy()
    with_it = case | pick('Case ferrule', 'Unlit incense', 'Joss stem', 'Paper band') | lid | tie
    with_it[cords.reshape(2, 5, 6)[:, 1:].ravel()] = True
    out[with_it] = goal + (v[with_it] - middle) @ turn.T
    rings = out[cords].reshape(10, 6, 3)
    out[cords] = (rings.mean(axis=1, keepdims=True) + thick * (rings - rings.mean(axis=1, keepdims=True))).reshape(-1, 3)
    end = out[tie][np.argsort(out[tie][:, 2])[:6]].mean(axis=0)
    level, tilt = upright(out[pick('Cap rim')])
    out[lid] = end + (out[lid] - end) @ level.T
    gear.data.vertices.foreach_set('co', out.astype('f').ravel())
    gear.data.update()
    one = g.weights_of(gear, b.names)[case].mean(axis=0)
    for bone in gear.vertex_groups:
        bone.remove(cords.tolist())
    for k in np.flatnonzero(one > .004):
        (gear.vertex_groups.get(b.names[k]) or gear.vertex_groups.new(name=b.names[k])).add(cords.tolist(), float(one[k]), 'REPLACE')
    print(f'PLUMB CASE {group}: it leaned {lean:.0f} degrees and its lid {tilt:.0f}, now upright, {1000. * drop:.0f} mm lower and '
          f'{1000. * ((middle - eye) @ way - far):.0f} mm nearer to the robe', flush=True)


def rest_ends(w, names, on, gap=.005, reach=.03, soft=10, pose='stance'):
    """Lay the hanging ends of a sash clear on the cloth behind them, in the pose. A fold of that cloth stood through the edge of one.

    names: the ends. Where one lies over another, both rise together. on: the cloth. gap: metres from it to the back of an end.
    soft: rounds that spread the lift, so that the end keeps its own folds.
    """
    b = w.body
    under = w.named(on)[0]
    f = under.faces
    bed = g.Skin(b.move(under.v, g.dense(under.w), pose), np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]])))
    ends = [w.named(n)[0] for n in names]
    tables = [g.dense(q.w) for q in ends]
    size = np.cumsum([0] + [len(q.v) for q in ends])
    x = start = np.concatenate([b.move(q.v, t, pose) for q, t in zip(ends, tables)])
    face = np.concatenate([np.sort(np.where(q.faces < 0, q.faces[:, :1], q.faces), axis=1) + k for q, k in zip(ends, size)])
    mean = _means(np.concatenate((face[:, [0, 1, 2]], face[:, [1, 2, 3]])), len(x))
    out = np.median(bed.nearest(x)[1], axis=0) * [1., 1., 0.]
    out = out / np.linalg.norm(out)
    flat = x - (x @ out)[:, None] * out
    beside = np.array([np.linalg.norm(flat - p, axis=1) < .012 for p in flat])
    for _ in range(6):
        near, n, _, d = bed.nearest(x)
        off = np.linalg.norm(x - near - n * g.dot(x - near, n)[:, None], axis=1)
        need = np.where((d > -reach) & (d < gap) & (off < .004) & (n @ out > .2), (gap - d) / np.maximum(n @ out, .4), 0.)
        if need.max() < .0004:
            break
        wide = np.array([need[k].max() for k in beside])
        for _ in range(soft):
            wide = np.maximum(need, mean(wide))
        x = x + wide[:, None] * out
    for q, t, i, j in zip(ends, tables, size, size[1:]):
        q.v = b.unpose(x[i:j], t, pose)
        if q.near is not None:
            q.near = q.v[:len(q.near)].copy()
    print(f'REST {", ".join(names)}: lifted by at most {1000. * np.linalg.norm(x - start, axis=1).max():.0f} mm, {int((need > .001).sum())} points still nearer than asked', flush=True)


def slim_cuff(w, cuffs, much=.008, until=.95, room=.0006, spare=None):
    """Take in the end of a wrist cuff that goes into a hanging sleeve. It came through the mouth of the sleeve by a millimetre, and the
    facing there began with a square corner.

    much: metres at the end in the sleeve. until: share of its length after which it keeps its width. room: metres it stays off the arm.
    spare: {cuff: [degrees round it from above, half width]}, a side that keeps its width, because it hides where the skin ends.
    """
    b = w.body
    arm = g.Skin(b.v, b.tri[~b.gone])
    for name in cuffs:
        piece = w.named(name)[0]
        rows, cols, _ = piece.notes['ring']
        middle = piece.v[:rows * cols].reshape(rows, cols, 3).mean(axis=1)
        way = g.unit(middle[-1] - middle[0])
        t = (piece.v - middle[0]) @ way / np.linalg.norm(middle[-1] - middle[0])
        out = piece.v - middle[0] - (((piece.v - middle[0]) @ way)[:, None] * way)
        out = out - np.stack([np.interp(np.clip(t, 0., 1.), np.linspace(0., 1., rows), (middle - middle[0] - ((middle - middle[0]) @ way)[:, None] * way)[:, k]) for k in range(3)], axis=1)
        far = np.linalg.norm(out, axis=1)
        less = much * g.step(until, .35 * until, t)
        if spare and name in spare:
            up = g.unit(np.array([0., 0., 1.]) - way * way[2])
            turn = np.degrees(np.arctan2(out @ np.cross(way, up), out @ up))
            away = abs((turn - spare[name][0] + 180.) % 360. - 180.)
            less = less * g.step(spare[name][1], spare[name][1] + 25., away)
        off = arm.nearest(piece.v)[3]
        less = np.where(abs(off) < .02, np.minimum(less, np.maximum(off - room, 0.)), less)
        # Both sides and both rims go together, and neighbours too.
        net = np.minimum(less[:rows * cols], less[rows * cols:2 * rows * cols]).reshape(rows, cols)
        near = lambda a: (np.roll(a, 1, 1), np.roll(a, -1, 1), np.r_[a[:1], a[:-1]], np.r_[a[1:], a[-1:]])
        net = np.minimum.reduce([net, *near(net)])
        for _ in range(4):
            net = .5 * net + .125 * sum(near(net))
        less = np.concatenate((net.ravel(), net.ravel(), net[0], net[-1]))
        piece.v = piece.v - out / np.maximum(far, 1e-6)[:, None] * less[:, None]
        if piece.near is not None:
            piece.near = piece.v[:len(piece.near)].copy()
        print(f'SLIM CUFF {name}: taken in by {1000. * less.max():.0f} mm in the sleeve', flush=True)


def loop_over(w, name, sash, plate, colour, wide=.009, thick=.0018, start=.42, behind=.030, tile='Leather', seed=91):
    """A leather loop that holds the plate of a belt prop: it comes out of the plate, runs up over the edge of the sash and goes down
    behind it. Without it nothing one could see held the plate. Call it after hook_on().

    plate: the prop, as in the catalog. start: where on its height the loop comes out, 0 below. behind: metres it goes down behind the sash.
    """
    import core
    import strip
    b, band = w.body, w.named(sash)[0]
    p = core.vertices(w.ctx.gear)[strip.pick(w.ctx, [plate])]
    middle = p.mean(axis=0)
    out = g.unit((middle - w.spine(middle[2:3])[0]) * [1., 1., 0.])
    up = np.linalg.eigh(np.cov((p - middle).T))[1][:, 2]
    up = up * np.sign(up[2])
    side = g.unit(np.cross(up, out))
    out = np.cross(side, up)
    t, o = (p - middle) @ up, (p - middle) @ out
    face, back, top, low = o.max(), o.min(), t.max(), t.min()
    here = band.v[(abs((band.v - middle) @ side) < .012) & ((band.v - middle) @ out > -.05)]
    edge = max(top, ((here - middle) @ up).max()) + .0014             # over the higher of the two
    deep = back - .0085                                               # behind the cloth of the sash
    first = low + start * (top - low)
    line = np.array([[first, face - .003], [first + .002, face + .0012], [first + .010, face + .0016], [(first + top) / 2., face + .0014],
                     [edge - .006, face + .0014], [edge - .001, face - .001], [edge + .0008, (face + back) / 2.], [edge - .001, deep + .003],
                     [edge - .007, deep], [edge - behind, deep]])
    run = g.lengths(np.c_[line, np.zeros(len(line))])
    at = np.linspace(0., run[-1], 26)
    line = np.stack([np.interp(at, run, line[:, k]) for k in range(2)], axis=1)
    for _ in range(2):
        line[1:-1] = .25 * line[:-2] + .5 * line[1:-1] + .25 * line[2:]
    x = np.linspace(-.5, .5, 5) * wide
    q = middle + line[:, :1, None] * up + line[:, 1:, None] * out + x[None, :, None] * side
    u, v = np.tile(x + wide / 2., (len(q), 1)), np.tile(at[:, None], (1, len(x)))
    piece = g.sheet(name, tile, q, u, v, g.paint(q, colour, seed, mottle=.08), thick, hem=.0003, hem_width=.0025, out=middle - .02 * out, wear=.45, kind='small')
    table = g.dense(band.w)[np.argsort(np.linalg.norm(band.v - middle, axis=1))[:40]].mean(axis=0)
    w.add(g.rigid(piece, table / table.sum()))
    print(f'LOOP OVER {name}: {1000. * (edge - first):.0f} mm of it are seen on the plate', flush=True)


def end_stitches(w, on, below):
    """Let the stitches of the armholes end where the seam goes under the arm. At that sharp turn they stood beside the outline of the cloth.
    below: height in the bind pose."""
    gone = 0
    for piece in [p for p in w.pieces if p.name.startswith(f'{on} seam')]:
        keep = piece.v.reshape(-1, 4, 3).mean(axis=1)[:, 2] > below
        rows, stay = np.repeat(keep, 4), keep[piece.faces[:, 0] // 4]
        place = np.cumsum(rows) - 1
        gone += int((~keep).sum())
        piece.v, piece.w, piece.dye, piece.near = piece.v[rows], g.dense(piece.w)[rows], piece.dye[rows], None
        piece.faces, piece.uv = place[piece.faces[stay]], piece.uv[stay]
    print(f'END STITCHES {on}: {gone} under the arms went', flush=True)


def under_hem(w, names, sash, gap=.003, most=.011, above=.03, below=.022):
    """Lay the top of a skirt behind the lower edge of a sash all round. A fold stood over that edge as a small peak.

    gap: metres between the two. most: metres a point goes in at the most. above: how far up behind the sash. below: metres under the edge in which the skirt comes out again.
    """
    band = w.named(sash)[0]
    rows, cols, _ = band.notes['ring']
    v = band.v[:rows * cols]
    middle = np.median(v, axis=0)
    way = lambda q: np.arctan2(q[:, 0] - middle[0], middle[1] - q[:, 1])
    far = lambda q: np.linalg.norm(q[:, :2] - middle[:2], axis=1)
    turn = np.linspace(-np.pi, np.pi, 72, endpoint=False)
    near = [abs((way(v) - a + np.pi) % (2. * np.pi) - np.pi) < .10 for a in turn]
    low = np.array([v[k, 2].min() for k in near])
    size = np.array([far(v[k][v[k, 2] < z + .003]).max() for k, z in zip(near, low)])
    for name in names:
        piece = w.named(name)[0]
        a, r = way(piece.v), far(piece.v)
        z = piece.v[:, 2] - np.interp(a, turn, low, period=2. * np.pi)
        edge = np.interp(a, turn, size, period=2. * np.pi) - gap
        less = np.clip(r - edge, 0., most) * g.step(-below, -.002, z) * (z < above)
        piece.v = piece.v - g.unit((piece.v - middle) * [1., 1., 0.]) * less[:, None]
        if piece.near is not None:
            piece.near = piece.v[:len(piece.near)].copy()
        print(f'UNDER HEM {name}: in by at most {1000. * less.max():.1f} mm', flush=True)


def write_body(w):
    """Write the body as it is now into its mesh. hair_off() and hair_on() change it in memory only, and hang() wrote the form without the long
    hair in between. Another step that shaped the body wrote it back until now. Call it right after hair_on()."""
    w.body.reshape(w.body.v)
    print('WRITE BODY: the mesh has the hair again', flush=True)


OWN = {'hang': hang, 'gathers': gathers, 'clear_lining': clear_lining, 'soft_seams': soft_seams, 'hug_sash': hug_sash, 'unfold': unfold, 'thin_lining': thin_lining, 'fresh_weave': fresh_weave, 'heal_robe': heal_robe, 'hang_free': hang_free, 'hang_low': hang_low, 'plumb_case': plumb_case, 'room_pleat': room_pleat, 'rest_ends': rest_ends, 'slim_cuff': slim_cuff, 'loop_over': loop_over, 'end_stitches': end_stitches, 'write_body': write_body, 'under_hem': under_hem, 'sew_edge': sew_edge, 'bind_band': bind_band, 'round_mouth': round_mouth, 'straight_armholes': straight_armholes, 'round_folds': round_folds, 'drop_cuff': drop_cuff, 'hide_rim': hide_rim, 'slim_under': slim_under, 'wrist_cuff': wrist_cuff, 'lay_trims': lay_trims}
