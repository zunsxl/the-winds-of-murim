"""The tea host's fitted sleeves, jacket and pleated skirt."""
import numpy as np

import core
import garment as g

hang, slim_under, wrist_cuff, unfold, hang_free = (getattr(core.hook(22, 'costume'), k) for k in ('hang', 'slim_under', 'wrist_cuff', 'unfold', 'hang_free'))      # the attendant's robe is made the same way


def press_behind(w, on, places, radius, deep=.005, reach=.020):
    """Press what is left of the sculpted clothes behind a garment, round a few places. A scrap of old cord came through.

    It goes straight in towards the middle of the body: in such a crumpled scrap the normals point anywhere. on: the garment that
    has to cover it. places: [x, y, z], bind pose. radius: metres round each, the push fades out over its outer third. deep: metres
    behind the outer side of the cloth. reach: what stands further out in front is something else, such as a hand.
    """
    b, piece = w.body, w.named(on)[0]
    f = np.asarray(piece.faces)
    skin = g.Skin(piece.v, np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]])))
    far = np.min([np.linalg.norm(b.v - np.asarray(q), axis=1) for q in places], axis=0)
    near = np.flatnonzero((far < radius) & (b.arm < .2))
    way = g.unit((b.v[near] - w.spine(b.v[near, 2])) * [1., 1., 0.])
    hit, _ = skin.ray(b.v[near] + way * .10, -way, .16)                  # the outer side of the garment
    out = g.dot(b.v[near] - hit, way)
    push = np.where(np.isfinite(out) & (out > -deep) & (out < reach), out + deep, 0.) * g.step(radius, .67 * radius, far[near])
    v = b.v.copy()
    v[near] -= way * push[:, None]
    print(f'PRESS BEHIND {on}: {int((push > 2e-4).sum())} points in by at most {1000. * push.max():.0f} mm', flush=True)
    b.reshape(v)


def dull_folds(w, on, sharp=32., pose='stance'):
    """Ease the tight folds of a padded garment after hang(). Padding cannot crease, and its relief would stand in such folds as spikes.

    sharp: degrees between two neighbouring points above which their surroundings are evened. The edges keep their place.
    """
    b, made = w.body, w.shells[on]
    v, tri, piece, rows = made['v'], made['tri'], made['piece'], np.arange(len(made['v']))
    free = np.ones(len(v))
    free[np.concatenate(made['loops'])] = 0.
    table = g.dense(made['w'])
    x = b.move(v, table, pose)
    y = _dull(b, x, tri, free, sharp)
    core.hook(22, 'costume')._follow(w, on, b.unpose(y, table, pose) - v)
    x2 = b.move(piece.v[rows], table, pose)                       # the relief of the padding
    y2 = _dull(b, x2, tri, free, sharp)
    piece.v[rows] = b.unpose(y2, table, pose)
    print(f'DULL FOLDS {on}: {int((np.linalg.norm(y - x, axis=1) > .001).sum())} points of the cloth and {int((np.linalg.norm(y2 - x2, axis=1) > .001).sum())} of the padding eased', flush=True)


def _dull(b, x, tri, free, most, passes=80):
    """Even out the neighbourhood of every edge where a surface turns by more than `most` degrees."""
    from costume_shell import _average
    e, x = g.edges_of(tri), x.copy()
    for _ in range(passes):
        n = b.vertex_normals(x, tri)
        bad = e[(g.dot(n[e[:, 0]], n[e[:, 1]]) < np.cos(np.radians(most))) & (free[e] > 0.).any(axis=1)]
        if not len(bad):
            break
        k = np.zeros(len(x))
        k[bad] = 1.
        for _ in range(3):
            k = np.maximum(k, .75 * _average(k[:, None].repeat(3, axis=1), tri)[:, 0] * 1.6).clip(0., 1.)
        x += (.5 * k * free)[:, None] * (_average(x, tri) - x)
    return x


def keep_stitches(w, on):
    """Remember how the stitches lie on the garment as it was cut, before hang() moves it. lay_stitches() needs it."""
    made = w.shells[on]
    w.sewn = made['piece'].v[:len(made['v'])].copy(), [(p, p.v.copy()) for p in w.pieces if p.name.startswith(on) and p.name.endswith('stitches')]


def lay_stitches(w, on, least=.55, most=1.5, pose='stance'):
    """Lay every stitch on the garment as it hangs now, as long as it was sewn. It goes as one stiff piece with one set of weights, so no
    pose can stretch it. Carried point by point they had grown into slivers in the folds.

    least, most: where the cloth along a stitch is pressed together or pulled further than this, the fold has swallowed the seam, and it goes.
    """
    b, made = w.body, w.shells[on]
    was, rows = w.sewn
    n, tri, table = len(made['v']), made['tri'], g.dense(made['w'])
    now = b.move(made['piece'].v[:n], table, pose)
    old_n, new_n = b.vertex_normals(was, tri), b.vertex_normals(now, tri)
    skin = g.Skin(was, tri)
    for piece, v in rows:
        q = v.reshape(-1, 4, 3)
        c = q.mean(axis=1)
        co, _, face, _ = skin.nearest(c)
        t = tri[face]
        x, y, z = was[t].transpose(1, 0, 2)
        e, f, d = y - x, z - x, co - x
        ee, ef, ff = g.dot(e, e), g.dot(e, f), g.dot(f, f)
        det = np.maximum(ee * ff - ef * ef, 1e-18)
        split = lambda a: np.stack(((ff * g.dot(a, e) - ef * g.dot(a, f)) / det, (ee * g.dot(a, f) - ef * g.dot(a, e)) / det), axis=1)
        flat = lambda a, m: g.unit((a[t] * m[..., None]).sum(axis=1))
        s = split(d)
        share = np.clip(np.stack((1. - s.sum(axis=1), s[:, 0], s[:, 1]), axis=1), 0., 1.)
        share /= share.sum(axis=1, keepdims=True)
        way = g.unit(q[:, 2:].mean(axis=1) - q[:, :2].mean(axis=1))
        up = flat(old_n, share)
        way = g.unit(way - up * g.dot(way, up)[:, None])
        side = np.cross(up, way)
        r = q - c[:, None]
        local = np.stack([(r * a[:, None]).sum(axis=2) for a in (way, side)], axis=2)      # flat, as it was sewn
        k = split(way)
        x2, y2, z2 = now[t].transpose(1, 0, 2)
        along = (y2 - x2) * k[:, :1] + (z2 - x2) * k[:, 1:]
        stretch = np.linalg.norm(along, axis=1)
        up2 = flat(new_n, share)
        along = g.unit(along - up2 * g.dot(along, up2)[:, None])
        side2 = np.cross(up2, along)
        at = (now[t] * share[..., None]).sum(axis=1) + up2 * .0011
        new = at[:, None] + local[..., :1] * along[:, None] + local[..., 1:] * side2[:, None]
        same = g.dense((table[t] * share[..., None]).sum(axis=1))
        same = np.repeat(same, 4, axis=0)
        turned = np.abs(new_n[t] - up2[:, None]).max(axis=(1, 2)) > .75                    # a crease no thread lies in
        keep = (stretch > least) & (stretch < most) & ~turned
        rows4 = np.repeat(keep, 4)
        piece.v, piece.w = b.unpose(new.reshape(-1, 3), same, pose)[rows4], same[rows4]
        piece.dye, piece.near = piece.dye[rows4], None
        place = np.cumsum(rows4) - 1
        stay = keep[piece.faces[:, 0] // 4]
        piece.faces, piece.uv = place[piece.faces[stay]], piece.uv[stay]
        print(f'LAY STITCHES {piece.name}: {int(keep.sum())} of {len(keep)} stay, {int((stretch >= most).sum())} were pulled, {int((stretch <= least).sum())} pressed, {int(turned.sum())} in a crease', flush=True)


def clear_hands(w, on, room=.008, high=.085, most=.014, pose='stance'):
    """Hold both turned cuffs off the hands. The ball of the thumb came through the left one.

    room: metres between skin and cloth. high: how far up the sleeve the cloth gives way with it. most: metres it may move.
    """
    from costume_shell import _average
    b, made, bare = w.body, w.shells[on], core.hook(22, 'costume')._bare(w)
    v, tri, table = made['v'], made['tri'], g.dense(made['w'])
    x = b.move(v, table, pose)
    skin = g.Skin(b.move(b.v, b.w, pose), b.tri[bare[b.tri].all(axis=1) & ~b.gone & (b.arm[b.tri] > .5).all(axis=1) & (b.share('thumb', 'index', 'middle', 'ring', 'pinky')[b.tri] < .3).all(axis=1)])
    ends = [v[q] for q in made['loops'] if abs(v[q][:, 0].mean()) > .3]
    rim = np.concatenate(ends)
    near = np.array([np.linalg.norm(rim - p, axis=1).min() for p in v])
    free = g.step(high, .45 * high, near)
    rows, push = np.flatnonzero(free > 0.), np.zeros_like(x)
    for _ in range(8):
        co, n, _, off = skin.nearest((x + push)[rows])
        lack = np.zeros_like(x)
        lack[rows] = np.where((off < room) & (off > -.03), room - off, 0.)[:, None] * n
        push += lack
        for _ in range(8):                                        # the cloth round it goes along, less and less
            push = np.where((lack != 0.).any(axis=1)[:, None], push, .35 * push + .65 * _average(push, tri))
        size = np.linalg.norm(push, axis=1)[:, None]
        push *= np.minimum(1., most / np.maximum(size, 1e-9)) * (free > 0.)[:, None]
    y = x + push * free[:, None]
    core.hook(22, 'costume')._follow(w, on, b.unpose(y, table, pose) - v)
    print(f'CLEAR HANDS {on}: moved by at most {1000. * np.linalg.norm(y - x, axis=1).max():.0f} mm', flush=True)


def bare_arms(w, start=.05, reach=.002):
    """Take off what the sculpted figure still has of its old sleeves on both arms, down to where the skin of the hands begins. Scraps of
    it came through the crook of the elbow and hung below the wrist.

    start: metres down the arm from the shoulder joint. reach: metres beyond the wrist joint up to which old
    cloth goes. Further out the mask has spots on the hand itself, and the cuff covers the last of the cloth.
    """
    from costume_robe import _along
    b, bare, taken = w.body, core.hook(22, 'costume')._bare(w), 0
    for side, sign in (('l', 1.), ('r', -1.)):
        s, _, _, wrist = _along(b, side, b.v)
        mine = (b.arm > .5) & (b.v[:, 0] * sign > 0.) & (s > start) & (s < wrist + reach)
        old = mine[b.tri].all(axis=1) & (~bare)[b.tri].any(axis=1) & ~b.gone
        b.gone |= old
        taken += int(old.sum())
    b.trees.clear()
    print(f'BARE ARMS: {taken} triangles of the old sleeves taken off', flush=True)


def under_sleeve(w, name, side, colour, low=.03, end=.006, seed=46):
    """The narrow linen sleeve of the under robe, from below the elbow to the wrist. low, end: metres from the elbow, and past the wrist."""
    from costume_robe import _under_sleeve
    b = w.body
    a, e, h = (b.joint(f'{n}_{side}') for n in ('upperarm', 'lowerarm', 'hand'))
    one, two = np.linalg.norm(e - a), np.linalg.norm(h - e)
    _under_sleeve(w, name, side, colour, one + low, one + two + end, seed)


def _ring(a):
    """The middle of both neighbours round a ring, for rows of rings."""
    return .5 * (np.roll(a, 1, 1) + np.roll(a, -1, 1))


def _unrolled(x, tri, loop, mean, wide):
    """The end of a sleeve laid out by the way from its edge. Gives that way for every point, the points near the edge, the way evened
    out, the angle round the sleeve of those near points and the length of the edge."""
    e = g.edges_of(tri)
    long = np.linalg.norm(x[e[:, 0]] - x[e[:, 1]], axis=1)
    way = np.full(len(x), 9.)
    way[loop] = 0.
    for _ in range(60):
        for i, j in ((0, 1), (1, 0)):
            np.minimum.at(way, e[:, i], way[e[:, j]] + long)
    run = g.lengths(np.r_[x[loop], x[loop[:1]]])
    around = 2. * np.pi * run[:-1] / run[-1]
    near = np.flatnonzero(way < wide + .05)
    place = np.zeros((len(x), 2))
    place[loop] = np.stack((np.cos(around), np.sin(around)), axis=1)
    far = np.argmin(np.linalg.norm(x[near, None] - x[loop][None], axis=2), axis=1)
    place[near] = place[loop][far]
    calm = way.copy()
    for _ in range(400):
        q = mean(place)
        place[near] = q[near]
        place[loop] = np.stack((np.cos(around), np.sin(around)), axis=1)
    for _ in range(6):
        calm[near] = .5 * calm[near] + .5 * mean(calm)[near]
        calm[loop] = 0.
    return way, near, calm, np.arctan2(place[near][:, 1], place[near][:, 0]), run[-1]


def _room_needed(pieces, b, skin, tri, way, mean, held, wide, room, pose):
    """How far the end of a sleeve has to give way to the pieces inside it, for every point. held: metres that cloth and cuff take up."""
    need = np.zeros(len(way))
    for q in pieces:
        y = b.move(q.v, g.dense(q.w), pose)
        co, m, face, d = skin.nearest(y)
        beside = np.linalg.norm(y - co - m * g.dot(y - co, m)[:, None], axis=1) > .002
        much = np.where((abs(d) < .03) & ~beside & (way[tri[face]].min(axis=1) < wide + .02), d + held, 0.).clip(0., room)
        for k in range(3):
            np.maximum.at(need, tri[face][:, k], much)
    for k in range(60):
        need = np.maximum(need, .985 * mean(need)) if k < 20 else .5 * need + .5 * mean(need)
    return need


def _outer_side(on_cloth, at, skin, high, even, wide):
    """The outer side of a turned cuff, one ring for every way from the edge in `at`, and the normals of the cloth under it."""
    p, m = (np.stack(q) for q in zip(*(on_cloth(s) for s in at)))
    for _ in range(even):
        for much in (.5, -.52, .5, -.52):                         # evens the outline and keeps its width
            p = p + much * (_ring(p) - p)
        p[1:-1] = .5 * p[1:-1] + .25 * (p[:-2] + p[2:])
        p = g.lie(p, skin, high, 2)
    _, up, _, d = skin.nearest(p.reshape(-1, 3))
    over = np.maximum(d - high, 0.).reshape(p.shape[:2]) * g.step(.45, 1., at / wide)[:, None]
    p = p - up.reshape(p.shape) * over[..., None]
    return g.lie(p, skin, high, 3), m


def _inner_side(on_cloth, first, normal, cloth, high, deep):
    """Round the edge and in. first, normal: the first ring of the outer side. cloth: thickness of the sleeve. Gives the three inner rings,
    the lip, the way out of the sleeve, and the cloth with its normals where the inner rings lie."""
    out = g.unit(on_cloth(.0)[0] - on_cloth(.012)[0])
    for _ in range(12):
        out = g.unit(out + _ring(out[None])[0])
    lip = first - normal * (high + cloth / 2.)
    lip = lip + out * .003
    within = [on_cloth(s) for s in (deep, .5 * deep, .003)]
    inner = np.stack([a - c * (cloth + high) for a, c in within])
    for _ in range(4):
        for much in (.5, -.52):
            inner = inner + much * (_ring(inner) - inner)
    return inner, lip, out, within


def _calm_front(whole, share, waves):
    """Make the front border of a cuff a calm curve. Towards the back it takes the form of the cloth. share: how far back each outer ring lies."""
    wave = np.fft.rfft(whole, axis=1)
    calm = np.fft.irfft(wave * (np.arange(wave.shape[1]) <= waves)[None, :, None], whole.shape[1], axis=1)
    keep = np.r_[g.step(.0, 1., np.zeros(4)), g.step(.15, .8, share)][:, None, None]
    return g.lerp(calm, whole, keep)


def _go_round(whole, pieces, b, way_out, thick, pose):
    """Let both sides of a cuff go round the pieces that lie inside it. way_out: the normals of the cloth at every ring."""
    f, y, k = [], [], 0
    for q in pieces:
        y.append(b.move(q.v, g.dense(q.w), pose))
        f += [q.faces[:, :3] + k, q.faces[q.faces[:, 3] >= 0][:, [0, 2, 3]] + k]
        k += len(q.v)
    core_ = g.Skin(np.concatenate(y), np.concatenate(f))
    asked = np.repeat(np.array([.0030] * 3 + [.0045] + [.0030 + thick + .0012] * (len(whole) - 4)), whole.shape[1])
    for _ in range(4):
        _, c, _, d = core_.nearest(whole.reshape(-1, 3))
        facing = g.dot(c, way_out.reshape(-1, 3)) > .2
        off = np.where((d < asked) & (d > -.014) & facing, asked - d, 0.).reshape(whole.shape[:2])
        wide = off
        for _ in range(10):
            wide = np.maximum(off, .5 * wide + .5 * _ring(wide[..., None])[..., 0])
        wide = np.maximum(wide, .9 * np.maximum(np.r_[wide[1:], wide[-1:]], np.r_[wide[:1], wide[:-1]]))
        whole = whole + way_out * wide[..., None]
    return whole


def _yield_inside(pieces, b, robe, ends, away, most, pose):
    """Where the pieces inside a cuff still touch its lip, they give way a little. ends, away: points of the lip and their normals. most: metres."""
    for q in pieces:
        hold = g.dense(q.w)
        y = b.move(q.v, hold, pose)
        far = np.linalg.norm(y[:, None] - ends[None], axis=2)
        k = far.argmin(axis=1)
        less = np.where(far.min(axis=1) < .009, np.clip(g.dot(y - ends[k], away[k]) + .0035, 0., most), 0.)
        corner = np.sort(np.where(q.faces < 0, q.faces[:, :1], q.faces), axis=1)
        mean = robe._means(np.concatenate((corner[:, :3], corner[:, 1:])), len(y))
        for _ in range(8):
            less = np.maximum(less, .93 * mean(less))
        q.v = b.unpose(y - away[k] * less[:, None], hold, pose)
        if q.near is not None:
            q.near = q.v[:len(q.near)].copy()


def _tuck_end(x, near, way, p, m, out, back, wide, thick):
    """Draw the end of a sleeve back between both sides of its cuff, and what lies under the outer side in under it. Changes x.

    p: all rings of the cuff, three inner ones, the lip and the outer side. m: the normals of the cloth under the outer side.
    """
    lip, (rows, columns) = p[3], (len(p) - 3, p.shape[1])
    far = np.array([np.argmin(np.linalg.norm(lip - q, axis=1)) for q in x[near]])
    x[near] -= out[far] * (back * g.step(2.2 * back, 0., way[near]))[:, None]
    f = g.grid_faces(rows, columns, 0, True, False)
    outer = g.Skin(p[3:].reshape(-1, 3), np.concatenate((f[:, :3], f[:, [0, 2, 3]])))
    sign = np.sign(np.median(g.dot(outer.nearest(p[6:-1].reshape(-1, 3))[1], np.concatenate((m[:1], m))[3:-1].reshape(-1, 3))))
    below = np.flatnonzero(way < wide - .004)
    for _ in range(4):
        _, c, _, d = outer.nearest(x[below])
        c, d = c * sign, d * sign
        low = np.where(abs(d) < .03, np.maximum(d + thick / 2. + .0024, 0.), 0.) * g.step(wide - .004, wide - .014, way[below])
        x[below] -= c * low[:, None]


def turned_cuff(w, name, on, inside=(), wide=.058, lift=.0026, thick=.0024, deep=.026, room=.006, back=.012, rows=9, columns=72, even=10, waves=3, yields=.003, stiff=5, pose='stance'):
    """Make a turned cuff again as one ring that goes round the end of the sleeve: from inside round the edge and back over the cloth.

    It is laid out on the sleeve itself, by the way from its edge, so it bends with it and its upper border lies on the cloth all round.
    on: the garment it belongs to. inside: names of the pieces that have to fit into it, the sleeve makes room for them. wide, deep: metres outside and inside. lift: room to the cloth. even: rounds that smooth it.
    room: metres by which the sleeve may be widened for what is
    inside, the cuff goes round the rest. back: metres by which the end of the sleeve is drawn back between both sides of the cuff.
    yields: metres by which what is inside may give way.
    waves: how often the front border may rise and fall. stiff: rounds that let neighbours go together.
    """
    b, made, old = w.body, w.shells[on], w.named(name)[0]
    robe, inside = core.hook(22, 'costume'), w.named(list(inside)) if inside else []
    table, side = g.dense(made['w']), np.sign(old.v[:, 0].mean())
    v, tri = made['v'], made['tri']
    x = b.move(v, table, pose)
    loop = min((q for q in made['loops'] if v[q][:, 0].mean() * side > .3), key=len)
    mean = robe._means(tri, len(x))
    way, near, calm, turn, length = _unrolled(x, tri, loop, mean, wide)
    size = length / (2. * np.pi)
    need = _room_needed(inside, b, g.Skin(x, tri, table), tri, way, mean, made['thick'] + 2. * lift + thick + .001, wide, room, pose)
    x = x + b.vertex_normals(x, tri) * (need * g.step(wide + .045, wide + .01, way))[:, None]
    skin, n = g.Skin(x, tri, table), b.vertex_normals(x, tri)
    at = np.linspace(.003, wide, rows - 1)
    round_ = np.linspace(-np.pi, np.pi, columns, endpoint=False)

    def on_cloth(s):
        off = (turn[None] - round_[:, None] + np.pi) % (2. * np.pi) - np.pi
        d = (off * size) ** 2 + (calm[near][None] - s) ** 2
        k = np.exp(-.5 * (d - d.min(axis=1, keepdims=True)) / .006 ** 2)
        k /= k.sum(axis=1, keepdims=True)
        return k @ x[near], g.unit(k @ n[near])

    high = lift + thick / 2.
    p, m = _outer_side(on_cloth, at, skin, high, even, wide)
    inner, lip, out, within = _inner_side(on_cloth, p[0], m[0], made['thick'], high, deep)
    p = _calm_front(np.concatenate((inner, lip[None], p)), at / wide, waves)      # three inner rings, the lip, the outer side
    under = 4 + np.flatnonzero(at > back + .006)[0]
    p[under:] = g.lie(p[under:], skin, high, 3)
    sunk = 0.
    if inside:
        start, way_out = p, np.concatenate((np.stack([c for _, c in within]), m[:1], m))
        p = _go_round(p, inside, b, way_out, thick, pose)
        sunk = np.linalg.norm(p - start, axis=2).max()
        _yield_inside(inside, b, robe, p[3:8].reshape(-1, 3), way_out[3:8].reshape(-1, 3), yields, pose)
    _tuck_end(x, near, way, p, m, out, back, wide, thick)
    robe._follow(w, on, b.unpose(x, table, pose) - made['v'])
    dye = np.tile(old.dye.mean(axis=0) * [1., 1., 1., 0.], (len(p) * columns, 1))
    dye[:, :3] *= (1. + .05 * g.noise(p.reshape(-1, 3), .03, 71))[:, None]
    new = g.ring_sheet(name, old.tile, p, dye, thick, wear=.25, hem=.0003, kind=old.kind)
    ties = skin.weigh(p.reshape(-1, 3)).reshape(len(p), columns, -1)
    ties[:3] = np.stack([skin.weigh(a) for a, _ in within])
    for _ in range(stiff):
        ties = .5 * ties + .5 * _ring(ties)
    g.spread_ring(new, ties)
    new.v = b.unpose(new.v, g.dense(new.w), pose)
    new.near = new.v.copy()
    w.pieces[next(k for k, q in enumerate(w.pieces) if q is old)] = new
    off = skin.nearest(p[-1])[3]
    print(f'TURNED CUFF {name}: its upper border lies {1000. * off.min():.1f} to {1000. * off.max():.1f} mm over the cloth, {100. * length:.0f} cm round, the sleeve made {1000. * need.max():.0f} mm of room, the cuff {1000. * sunk:.0f} more', flush=True)


def part_cuffs(w, outer, inner, over=.0010, apart=.0018, near=.008, deep=.016, pose='stance'):
    """Free the edge of an inner cuff from the skin, and the turned side of the cuff round it from that edge. Both touched by a millimetre at
    the root of the thumb. Only points that touch move, and their neighbours a little. The outer side of the outer cuff stays.

    over: metres from the skin to the edge of the inner cuff. apart: metres from there to the turned side. near, deep: how far in a touch is looked for, of the one
    and of the other.
    """
    b, one, two = w.body, w.named(inner)[0], w.named(outer)[0]
    corners = lambda p: np.concatenate((p.faces[:, :3], p.faces[p.faces[:, 3] >= 0][:, [0, 2, 3]]))
    robe = core.hook(22, 'costume')

    def free(piece, may, skin, gap, near):
        """Move the points of a piece that may move to `gap` off a surface, softly."""
        table = g.dense(piece.w)
        x = start = b.move(piece.v, table, pose)
        mean = robe._means(corners(piece), len(x))
        for _ in range(6):
            co, n, _, d = skin.nearest(x)
            aside = np.linalg.norm(x - co - n * g.dot(x - co, n)[:, None], axis=1)
            need = np.where(may & (d < gap) & (d > -near) & (aside < .001), gap - d, 0.)
            if need.max() < .0002:
                break
            push = n * need[:, None]
            soft = push.copy()
            for _ in range(3):
                soft = .5 * soft + .5 * mean(soft)
            x = x + np.where((need > 0.)[:, None], push, soft * may[:, None])
        piece.v = b.unpose(x, table, pose)
        if piece.near is not None:
            piece.near = piece.v[:len(piece.near)].copy()
        return 1000. * np.linalg.norm(x - start, axis=1).max()

    rows, cols, _ = one.notes['ring']
    row = np.r_[np.tile(np.repeat(np.arange(rows), cols), 2), np.zeros(cols, int), np.full(cols, rows - 1)]
    hand = b.tri[~b.gone]
    first = free(one, row >= rows - 4, g.Skin(b.move(b.v, b.w, pose), hand), over + .0011, near)      # half its own thickness more
    size, face = rows * cols, corners(one)
    rows, cols, _ = two.notes['ring']
    row = np.r_[np.tile(np.repeat(np.arange(rows), cols), 2), np.zeros(cols, int), np.full(cols, rows - 1)]
    second = free(two, row <= 3, g.Skin(b.move(one.v, g.dense(one.w), pose), face[(face < size).all(axis=1)]), apart, deep)
    print(f'PART CUFFS {outer}: the inner edge moved by at most {first:.1f} mm, the turned side by {second:.1f}', flush=True)


def free_pleats(w, name, across, ease):
    """Open two pressed folds behind the right knee where their edges narrowed below the cloth thickness.

    Keep the weights and restore the lining at the original thickness. At the hem, move both centre folds
    across between the calves and give the back fold room to turn over its lip. Dimensions are in metres.
    """
    skirt = w.named(name)[0]
    rows, cols, _ = skirt.notes['ring']
    sides = skirt.v[:2 * rows * cols].reshape(2, rows, cols, 3)
    centre = sides.mean(axis=0)
    half = .5 * (sides[0] - sides[1])
    x, y, z = np.moveaxis(centre, -1, 0)
    knee = g.step(-.185, -.135, x) * g.step(-.022, -.045, x) * g.step(.075, .115, y) * g.step(.18, .068, abs(z - .515))
    for _ in range(3):
        move = .25 * (np.roll(centre, -1, 1) + np.roll(centre, 1, 1) - 2. * centre)
        # At most 2 mm per pass, so the deep tuck in the middle keeps its shape.
        amount = knee * np.minimum(1., .002 / np.maximum(np.linalg.norm(move, axis=2), 1e-9))
        centre += move * amount[:, :, None]
    along = np.roll(centre, -1, 1) - np.roll(centre, 1, 1)
    normal = g.unit(np.cross(along, np.gradient(centre, axis=0)))
    if (normal * half).sum() < 0.:
        normal *= -1.
    half += knee[:, :, None] * (normal * np.linalg.norm(half, axis=2, keepdims=True) - half)
    sides[0], sides[1] = centre + half, centre - half
    # The cloth, lining and two rim rows share the same columns.
    apex = np.argmax(centre[-1, :, 1])
    fold = skirt.v.reshape(-1, cols, 3)[:, apex]
    fold[:, 1] += ease * g.step(.31, .25, fold[:, 2])
    x, y, z = skirt.v.T
    x += across * g.step(.47, .265, z) * g.step(.13, .03, abs(x + .006)) * g.step(.01, .082, abs(y))
    skirt.near = skirt.v.copy()


heal = core.hook(21, 'costume').heal                     # and so does the florist's jacket


OWN = {'hang': hang, 'slim_under': slim_under, 'wrist_cuff': wrist_cuff, 'unfold': unfold, 'hang_free': hang_free, 'free_pleats': free_pleats, 'heal': heal, 'turned_cuff': turned_cuff, 'part_cuffs': part_cuffs, 'dull_folds': dull_folds, 'keep_stitches': keep_stitches, 'lay_stitches': lay_stitches, 'clear_hands': clear_hands, 'bare_arms': bare_arms, 'under_sleeve': under_sleeve, 'press_behind': press_behind}
