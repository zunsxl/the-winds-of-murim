"""Steps of 10's own: folds that start at the armpits and at the sash, and the skirt of the vest under the sash."""
import numpy as np

import core
import garment as g


def _triangles(piece):
    q = np.asarray(piece.faces)
    return np.concatenate((q[:, :3], q[q[:, 3] >= 0][:, [0, 2, 3]]))


def _place(piece, v):
    """New places for a piece. The middle of its cloth, by which slip() and settle() measure it, goes along."""
    near = getattr(piece, 'near', None)
    if near is not None and len(near) == len(v):
        piece.near = near + v - piece.v
    piece.v = v


def order(w, names, on, gap=.004, inward=False, along=(), poses=('stance',), reach=.045, slope=.3, even=.02, below=0.):
    """Move hanging sheets off a neighbour, level and away from the body, where the two run through each other.

    names: the sheets that give way. on: the pieces that stay. The sheets come to lie `gap` in front of these, or with inward=True
    behind them. Both sides of a sheet and its rim go together, so it keeps its thickness. slope: how steeply the shift may change
    along the cloth, even: metres over which it is evened out. along: stitches and fringes that follow the sheets.
    below: metres under the lower edge of a sash over which cloth that spreads at once like a shelf is held in too.
    """
    b, sign = w.body, -1. if inward else 1.
    row = np.eye(len(b.names))[[b.col['pelvis']]]
    homes, shifts = [], []
    for piece in w.named(list(names)):
        rows, cols, ring = piece.notes['grid']
        size, table = rows * cols, g.dense(piece.w)
        every = np.r_[np.arange(size), np.arange(size), ring]
        r, c = (np.linspace(0, n - 1, 4 * n - 3) for n in (rows, cols))
        up = np.zeros(size)
        for pose in poses:
            v, tri, count = [], [], 0
            for p in w.named(list(on)):
                v.append(b.move(p.v, g.dense(p.w), pose)), tri.append(_triangles(p) + count)
                count += len(p.v)
            skin, centre = g.Skin(np.concatenate(v), np.concatenate(tri)), b.move(b.joint('pelvis')[None], row, pose)[0]
            x = b.move(piece.v, table, pose)
            face, back = x[:size], x[size:2 * size]
            home, half = (face + back) / 2., np.median(np.linalg.norm(face - back, axis=1)) / 2.
            out = g.unit((home - centre) * [1., 1., 0.])
            far = np.linalg.norm(home[:, None] - home[None], axis=2)
            blur = np.exp(-(far / even) ** 2)
            blur /= blur.sum(axis=1, keepdims=True)
            for _ in range(8):
                spot = g.resample((home + sign * out * up[:, None]).reshape(rows, cols, 3), r, c)
                way = g.unit((spot - centre) * [1., 1., 0.]).reshape(-1, 3)
                hit = skin.ray(spot.reshape(-1, 3) + way * reach, -way, 2. * reach)[0]
                lack = np.nan_to_num(sign * g.dot(hit - spot.reshape(-1, 3), way) + gap + half, nan=0.).clip(0., None)
                if below:
                    flat = spot.reshape(-1, 3)
                    free = np.flatnonzero(~np.isfinite(hit[:, 0]))
                    for part in np.array_split(free, len(free) // 300 + 1):
                        close = np.linalg.norm(flat[part, None] - skin.v[None], axis=2).argmin(axis=1) if len(part) else part
                        rim = skin.v[close]
                        drop = rim[:, 2] - flat[part, 2]
                        wide = np.linalg.norm((flat[part] - centre)[:, :2], axis=1) - np.linalg.norm((rim - centre)[:, :2], axis=1)
                        lack[part] = np.where((drop > -.01) & (drop < below), (wide + gap - .9 * np.maximum(drop, 0.)) * g.step(below, .6 * below, drop), 0.).clip(0., reach)
                if lack.max() < .0003:
                    break
                lack = np.pad(lack.reshape(len(r), len(c)), 3)      # a corner carries what lies between it and the next ones
                need = np.max([lack[3 + i:3 + i + len(r), 3 + j:3 + j + len(c)] for i in range(-3, 4) for j in range(-3, 4)], axis=0)[::4, ::4]
                want = ((up + need.ravel() * (need.ravel() > 0.))[None] - slope * far).max(axis=1)
                up = np.maximum(up, blur @ want)
        x = b.move(piece.v, table, poses[0])
        home = (x[:size] + x[size:2 * size]) / 2.
        centre = b.move(b.joint('pelvis')[None], row, poses[0])[0]
        shift = sign * g.unit((home - centre) * [1., 1., 0.]) * up[:, None]
        homes.append(home), shifts.append(shift)
        _place(piece, b.unpose(x + shift[every], table, poses[0]))
        print(f'ORDER {piece.name}: {(up > 1e-4).sum()} of {size} places, at most {1000. * up.max():.1f} mm', flush=True)
    home, shift = np.concatenate(homes), np.concatenate(shifts)
    for piece in w.named(list(along)) if along else ():
        table = g.dense(piece.w)
        x = b.move(piece.v, table, poses[0])
        for part in np.array_split(np.arange(len(x)), len(x) // 400 + 1):
            far = np.linalg.norm(x[part, None] - home[None], axis=2)
            near = np.argsort(far, axis=1)[:, :4]
            k = 1. / np.maximum(np.take_along_axis(far, near, axis=1), 1e-4)
            x[part] += np.einsum('nk,nkx->nx', k / k.sum(axis=1, keepdims=True), shift[near])
        _place(piece, b.unpose(x, table, poses[0]))


def pulled(w, name, pulls, along=(), over=(), pose='stance', shade=.20, most=.016, soft=(), still=()):
    """Folds that start where cloth is held, at a strap, a sash, an armpit or an elbow, and widen and die out on their way.

    pulls: {"at": [x, y, z] in the bind pose, "to": [x, y, z], "count", "base": metres over which they start side by side, "spread": the
    same at their far end, "high": height in metres, "wide": half width of a ridge, "seed"}. name: a shell or a hanging sheet, or
    'body' for old sculpted cloth. along: stitches, patches and collars that go with it. over: pieces that lie on it and hold it down.
    still: sewn collars and cuffs. Nothing within 3 cm of them moves.
    soft: [x, y, z, reach], places where a hard bump of the sculpt is evened out first, by at most a centimetre.
    """
    b, body = w.body, name == 'body'
    if body:
        home, table, outer, tri, count = b.v, b.w, np.arange(len(b.v)), b.tri[~b.gone], len(b.v)
    else:
        piece = w.named(name)[0]
        home, table, tri = np.asarray(piece.v, 'd'), g.dense(piece.w), _triangles(piece)
        count = len(w.shells[name]['v']) if name in getattr(w, 'shells', {}) else np.prod(piece.notes['grid'][:2])
        tri = tri[(tri < count).all(axis=1)]
    x = b.move(home, table, pose)
    skin = g.Skin(x[:count], tri)
    n = b.vertex_normals(x[:count], tri)
    e = g.edges_of(tri)
    near = np.maximum(np.bincount(e.ravel(), minlength=count), 1)[:, None]
    mean = lambda q: np.stack([np.bincount(e[:, 0], q[e[:, 1], k], count) + np.bincount(e[:, 1], q[e[:, 0], k], count) for k in range(q.shape[1])], axis=1) / near
    for _ in range(6):
        n = g.unit(.5 * n + .5 * mean(n))
    first = x[:count].copy()
    for *at, reach in soft:
        k, y = g.step(reach, .15 * reach, np.linalg.norm(home[:count] - at, axis=1))[:, None], x[:count].copy()
        for _ in range(int(60 * max(1., (reach / .07) ** 2))):             # wide places take more rounds to come out even
            y += .6 * k * (mean(y) - y)
        go = y - x[:count]
        x[:count] += go * np.minimum(1., most / np.maximum(np.linalg.norm(go, axis=1), 1e-9))[:, None]
    if len(soft):
        skin = g.Skin(x[:count], tri)
    up, down = np.zeros(count), np.zeros(count)
    for q in pulls:
        a, c = (x[np.linalg.norm(home[:count] - np.asarray(q[k], 'd'), axis=1).argmin()] for k in ('at', 'to'))
        rng, many = np.random.default_rng(q.get('seed', 1)), q.get('count', 3)
        side = g.unit(np.cross(n[np.linalg.norm(x[:count] - (a + c) / 2., axis=1).argmin()], c - a))
        for k in range(many):
            s = (k + .5) / many - .5
            start = a + side * (s * q.get('base', .02) + rng.uniform(-.1, .1) * q.get('base', .02) / many)
            end = c + side * (s * q.get('spread', .1) + rng.uniform(-.2, .2) * q.get('spread', .1) / many)
            end = start + (end - start) * rng.uniform(.62, 1.)
            t = np.linspace(0., 1., 25)[:, None]
            line = start + (end - start) * t + side * np.sin(np.pi * t) * rng.uniform(-.07, .07) * np.linalg.norm(end - start)
            line = skin.nearest(line)[0]
            for _ in range(3):
                line[1:-1] = .25 * line[:-2] + .5 * line[1:-1] + .25 * line[2:]
            long = g.lengths(line)[-1]
            look = np.flatnonzero(((x[:count] > line.min(axis=0) - .08) & (x[:count] < line.max(axis=0) + .08)).all(axis=1))
            if not len(look):
                continue
            p, m = x[look], np.diff(line, axis=0)
            r = np.clip(np.einsum('pmk,mk->pm', p[:, None] - line[None, :-1], m) / np.maximum((m * m).sum(axis=1), 1e-12), 0., 1.)
            foot = line[None, :-1] + r[..., None] * m
            far = np.linalg.norm(p[:, None] - foot, axis=2)
            j = far.argmin(axis=1)
            i = np.arange(len(p))
            at, d = (j + r[i, j]) / len(m), far[i, j]
            sign = np.where(g.dot(np.cross(n[look], m[j]), p - foot[i, j]) > 0., 1., -1.)
            wide = q.get('wide', .014) * (.8 + .5 * at)
            s_ = d * sign * rng.choice((-1., 1.)) / wide               # one flank falls steeply into a narrow crease, the other runs out softly
            env = q.get('high', .006) * rng.uniform(.7, 1.) * g.step(0., min(.18, .02 / max(long, .02)), at) * g.step(1., .45, at)
            facing = g.step(-.1, .3, g.dot(n[look], n[look[d.argmin()]]) + .3)
            up[look] = np.maximum(up[look], env * facing * np.exp(-(s_ / np.where(s_ > 0., .7, 1.35)) ** 2))
            down[look] = np.maximum(down[look], .75 * env * facing * np.exp(-((s_ - 1.45) / .55) ** 2))
    for one in w.named(list(over)) if over else ():
        q = b.move(one.v, g.dense(one.w), pose)
        for part in np.array_split(np.flatnonzero(up + down > 1e-5), 12):
            if len(part):
                far = np.linalg.norm(x[part, None] - q[None], axis=2).min(axis=1)
                up[part] *= g.step(.004, .022, far)
    high = np.clip(up - down * g.step(.8, .2, up / np.maximum(up + down, 1e-6)), -most, most)
    high = np.maximum(high, mean(high[:, None])[:, 0] - .45 * most)               # no hole where two creases meet
    high = .75 * high + .25 * mean(high[:, None])[:, 0]
    calm = np.ones(count)
    for one in w.named(list(still)) if still else ():
        q = b.move(one.v, g.dense(one.w), pose)
        for part in np.array_split(np.arange(count), count // 400 + 1):
            calm[part] = np.minimum(calm[part], g.step(.030, .055, np.linalg.norm(x[part, None] - q[None], axis=2).min(axis=1)))
    high *= calm
    x[:count] = first + (x[:count] - first) * calm[:, None]
    if body:
        high *= ~b.head & (b.neck < .3)
    move = x[:count] + n * high[:, None] - first
    x[:count] = first
    held = [name] if not body else []
    inward = np.maximum(-g.dot(move, n), 0.)
    if not body and inward.max() > 5e-4:
        q, in_ = b.move(b.v, b.w, pose), np.flatnonzero(inward > 5e-4)
        near_ = np.flatnonzero(~b.head & (b.neck < .3) & (q > x[in_].min(axis=0) - .03).all(axis=1) & (q < x[in_].max(axis=0) + .03).all(axis=1))
        give = np.zeros_like(q)
        for part in np.array_split(near_, len(near_) // 300 + 1):
            far = np.linalg.norm(q[part, None] - first[None], axis=2)
            i = far.argmin(axis=1)
            give[part] = -n[i] * (inward[i] * g.step(.030, .012, far[np.arange(len(part)), i]))[:, None]
        b.reshape(b.unpose(q + give, b.w, pose))
    if body:
        b.reshape(b.unpose(x + move, table, pose))
    for one in w.named(held + list(along)):
        q = b.move(one.v, g.dense(one.w), pose)
        shift = np.empty_like(q)
        same = count if one.name == name else 0
        shift[:same] = move[:same]
        rest = np.arange(same, len(q))
        for part in np.array_split(rest, len(rest) // 300 + 1):
            far = np.linalg.norm(q[part, None] - x[None, :count], axis=2)
            i = np.argpartition(far, 3, axis=1)[:, :3]
            k = 1. / np.maximum(np.take_along_axis(far, i, axis=1), 1e-4)
            shift[part] = np.einsum('nk,nkx->nx', k / k.sum(axis=1, keepdims=True), move[i])
        _place(one, b.unpose(q + shift, g.dense(one.w), pose))
    if not body:
        tone = 1. - shade * np.clip(-high / max(-high.min(), 1e-6), 0., 1.) + .25 * shade * np.clip(high / max(high.max(), 1e-6), 0., 1.)
        piece.dye[:count, :3] *= tone[:, None]
        if name in getattr(w, 'shells', {}):
            made = w.shells[name]
            made['v'], made['n'] = piece.v[:count].copy(), b.vertex_normals(piece.v[:count], tri)
            made['skin'] = g.Skin(made['v'], made['tri'], made['w'])
    print(f'PULLED {name}: {(abs(high) > 3e-4).sum()} points, {1000. * high.max():.1f} mm up, {1000. * -high.min():.1f} mm down', flush=True)


def _relax(p, corner, tri, v, drawn, real, true, mask, part_, rounds):
    """The points p of a weave with one region laid out again, as rigid as possible. Its rim stays. None where it has no inside."""
    region, p = np.flatnonzero(mask), p.copy()
    rim = np.zeros(len(p), bool)
    rim[corner[~part_]] = True
    ids, t = np.unique(corner[region], return_inverse=True)
    t, free = t.reshape(-1, 3), ~rim[ids]
    # Each triangle laid flat in its true size, then turned to fit: as rigid as possible.
    a, b, c = v[tri[region]].transpose(1, 0, 2)
    x = np.linalg.norm(b - a, axis=1)
    e = (b - a) / x[:, None]
    along = g.dot(c - a, e)
    up = np.linalg.norm(c - a - along[:, None] * e, axis=1)
    part = np.arange(len(ids))                                  # each piece of weave faces its own way
    for _ in range(len(ids)):
        low = part.copy()
        for k in range(3):
            np.minimum.at(low, t[:, k], part[t].min(axis=1))
        if (low == part).all():
            break
        part = low
    side = np.sign(np.bincount(part[t[:, 0]], drawn[region], len(ids)))[part[t[:, 0]]]
    lay = true * np.stack((np.zeros((len(x), 2)), np.stack((x, 0. * x), axis=1), np.stack((along, abs(up) * side), axis=1)), axis=1)
    m = np.zeros((len(ids), len(ids)))
    pairs = ((0, 1, 2), (1, 2, 0), (2, 0, 1))
    weight = []
    for i, j, k in pairs:
        p1, p2 = lay[:, i] - lay[:, k], lay[:, j] - lay[:, k]
        cot = np.clip(g.dot(p1, p2) / np.maximum(abs(p1[:, 0] * p2[:, 1] - p1[:, 1] * p2[:, 0]), 1e-12), .05, 5.)
        weight.append(cot)
        for q, r, sign in ((i, i, 1.), (j, j, 1.), (i, j, -1.), (j, i, -1.)):
            np.add.at(m, (t[:, q], t[:, r]), sign * cot)
    if not free.any() or free.all() or free.sum() > 2500:
        return None
    q = p[ids].copy()
    solve = np.linalg.inv(m[np.ix_(free, free)] + 1e-9 * np.eye(int(free.sum())))
    for _ in range(rounds):
        cross = sum(wt[:, None, None] * np.einsum('ni,nj->nij', lay[:, i] - lay[:, j], q[t[:, i]] - q[t[:, j]]) for wt, (i, j, k) in zip(weight, pairs))
        turn = np.arctan2(cross[:, 0, 1] - cross[:, 1, 0], cross[:, 0, 0] + cross[:, 1, 1])
        rot = np.stack((np.stack((np.cos(turn), -np.sin(turn)), axis=1), np.stack((np.sin(turn), np.cos(turn)), axis=1)), axis=1)
        goal = np.zeros_like(q)
        for wt, (i, j, k) in zip(weight, pairs):
            d = wt[:, None] * np.einsum('nij,nj->ni', rot, lay[:, i] - lay[:, j])
            np.add.at(goal, t[:, i], d), np.add.at(goal, t[:, j], -d)
        q[free] = solve @ (goal[free] - m[np.ix_(free, ~free)] @ q[~free])
    p[ids] = q
    return p


def even_weave(w, name, least=.5, most=2., rings=(4, 7, 2), rounds=60, near=None):
    """Relax the weave where the cut has drawn it out: the UVs of a small region find their true size again. No point moves.

    A triangle whose weave runs below `least` or above `most` times the median of its piece starts a region, some rings of neighbours
    take a share. Every spot is cured by itself, and one that would turn a triangle over stays as it is. rings: the widths that are tried. Only the outer cloth counts, not turned hems. near: [x, y, z, reach] in the bind pose, only there. The rim of the region keeps its UVs, so no seam opens.
    """
    piece = w.named(name)[0]
    v, faces, uv = np.asarray(piece.v, 'd'), np.asarray(piece.faces), np.asarray(piece.uv, 'd').copy()
    quad = faces[:, 3] >= 0
    tri = np.concatenate((faces[:, :3], faces[quad][:, [0, 2, 3]]))
    owner = np.r_[np.arange(len(faces)), np.flatnonzero(quad)]
    slot = np.concatenate((np.tile([0, 1, 2], (len(faces), 1)), np.tile([0, 2, 3], (int(quad.sum()), 1))))
    flat = uv[owner[:, None], slot]
    _, corner = np.unique(np.concatenate((tri.reshape(-1, 1), flat.reshape(-1, 2).round(6)), axis=1), axis=0, return_inverse=True)
    corner = corner.reshape(tri.shape)                          # a point of the weave: a point of the cloth on one side of a seam

    shell = getattr(w, 'shells', {}).get(name)
    outer = (tri < (len(shell['v']) if shell else len(v))).all(axis=1)
    if near is not None:
        outer &= np.linalg.norm(v[tri].mean(axis=1) - near[:3], axis=1) < near[3]

    def scale(p):
        a, b, c = v[tri].transpose(1, 0, 2)
        x, y, z = p[corner].transpose(1, 0, 2)
        real = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        drawn = (y - x)[:, 0] * (z - x)[:, 1] - (y - x)[:, 1] * (z - x)[:, 0]
        # the finest and the coarsest direction of the weave in each triangle
        size = np.maximum(np.linalg.norm(b - a, axis=1), 1e-9)
        run = g.dot(c - a, b - a) / size
        high = np.maximum(real / size, 1e-9)
        first = (y - x) / size[:, None]
        second = ((z - x) - first * run[:, None]) / high[:, None]
        total, twist = g.dot(first, first) + g.dot(second, second), abs(first[:, 0] * second[:, 1] - first[:, 1] * second[:, 0])
        root = np.sqrt(np.maximum(total ** 2 - 4. * twist ** 2, 0.))
        return drawn, np.sqrt((total + root) / 2.), np.sqrt(np.maximum((total - root) / 2., 0.)), real

    p = np.zeros((corner.max() + 1, 2))
    p[corner.ravel()] = flat.reshape(-1, 2)
    drawn, wide, fine, real = scale(p)
    true = np.median(np.sqrt(wide * fine)[outer & (real > 1e-7)])
    bad = ((fine < least * true) | (wide > most * true)) & (real > 1e-7) & outer
    if not bad.any():
        return print(f'EVEN WEAVE {name}: nothing to do', flush=True)
    off = lambda x, y, r: float((((y < least * true) | (x > most * true)) & outer & r) @ real) * 5e3      # cm2
    before, spots, cured = off(wide, fine, outer), 0, 0

    def grown(some, count):
        some = some.copy()
        for _ in range(count):
            touch = np.zeros(len(p), bool)
            touch[corner[some]] = True
            some |= touch[corner].any(axis=1) & outer
        return some

    wide_ = np.flatnonzero(grown(bad, 2))                       # spots that lie within a few rings of each other are one
    label = np.arange(len(p))
    while True:
        low = label.copy()
        least_ = label[corner[wide_]].min(axis=1)
        for k in range(3):
            np.minimum.at(low, corner[wide_, k], least_)
        if (low == label).all():
            break
        label = low
    mine = np.full(len(tri), -1)
    mine[wide_] = label[corner[wide_, 0]]
    size = {k: real[(mine == k) & bad].sum() for k in np.unique(mine[wide_])}
    for k in sorted(size, key=size.get, reverse=True)[:40]:      # the largest first
        one = (mine == k) & bad
        spots += 1
        for width in rings:
            part_ = grown(one, width)
            q = _relax(p, corner, tri, v, drawn, real, true, part_ & (real > 1e-9), part_, rounds)
            if q is None:
                continue
            now, wide2, fine2, _ = scale(q)
            if not ((np.sign(now) != np.sign(drawn)) & part_).any() and off(wide2, fine2, part_) < .5 * off(wide, fine, part_):
                p, wide, fine, cured = q, wide2, fine2, cured + 1
                break
    uv[owner[:, None], slot] = p[corner]
    piece.uv = uv
    print(f'EVEN WEAVE {name}: {cured} of {spots} spots cured, off scale {before:.1f} cm2 before, {off(wide, fine, outer):.1f} now', flush=True)


def smooth_rim(w, at, reach, passes=60):
    """Take knobs off the sculpted rim of a sleeve. at: their middle in the bind pose. reach: metres, it fades out towards there."""
    b = w.body
    e = g.edges_of(b.tri)
    k = (g.step(reach, .55 * reach, np.linalg.norm(b.v - np.asarray(at), axis=1)) * ~b.head)[:, None]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(b.v)), 1)[:, None]
    v = b.v.copy()
    for _ in range(passes):
        mean = np.stack([np.bincount(e[:, 0], v[e[:, 1], q], len(v)) + np.bincount(e[:, 1], v[e[:, 0], q], len(v)) for q in range(3)], axis=1) / count
        v += .5 * k * (mean - v)
    far = np.linalg.norm(v - b.v, axis=1)
    b.reshape(v)
    print(f'SMOOTH RIM: {(far > .0005).sum()} points, at most {1000. * far.max():.1f} mm', flush=True)


def press_limb(w, side, along, most=1.06, joints=('lowerarm', 'hand')):
    """Press what stands out of a sculpted sleeve, such as an old knot, down to the cloth round it. along: metres from the first joint."""
    b = w.body
    a, c = (b.joint(f'{j}_{side}') for j in joints)
    way = g.unit(c - a)
    first = g.unit(np.cross(way, [0., 0., 1.]))
    second = np.cross(way, first)
    d = b.v - a
    s, x, y = d @ way, d @ first, d @ second
    r, turn = np.hypot(x, y), np.arctan2(y, x)
    own = np.flatnonzero((s > along[0] - .03) & (s < along[1] + .03) & (r < .12) & (b.share('upperarm', 'lowerarm', tail='_' + side) > .5))
    limit = np.full(len(b.v), np.inf)
    for k in own:
        away = np.abs((turn[own] - turn[k] + np.pi) % (2. * np.pi) - np.pi)
        limit[k] = np.quantile(r[own][(away < 2.) & (np.abs(s[own] - s[k]) < .025)], .35) * most
    fade = g.step(along[0] - .012, along[0], s) * g.step(along[1] + .012, along[1], s)
    over = np.maximum(r - limit, 0.) * fade
    new = np.where(over > 0., r - .96 * over, r)
    move = (new / np.maximum(r, 1e-6) - 1.)[:, None] * (x[:, None] * first + y[:, None] * second)
    b.reshape(b.v + np.where((over > 0.)[:, None], move, 0.))
    print(f'PRESS LIMB {side}: {int((over > 5e-4).sum())} points, at most {1000. * over.max():.1f} mm', flush=True)


hang_free = core.hook(22, 'costume').hang_free      # the attendant's robe hangs the same way


def seat_rim(w, band, side, over=.030, lift=.0010, joints=('lowerarm', 'hand')):
    """Lay the edge of a limb band that is nearer to the hand down on to the sleeve. It stood off it, and one looked into the band.

    What lies on the band goes along. over: metres from that edge in which the band narrows. lift: metres from its inner side to the sleeve.
    """
    b, pieces = w.body, [p for p in w.pieces if p.name.startswith(band)]
    a, c = (b.joint(f'{j}_{side}') for j in joints)
    way = g.unit(c - a)
    first = g.unit(np.cross(way, [0., 0., 1.]))
    second = np.cross(way, first)
    tri = b.tri[~b.gone]
    tri = tri[(np.linalg.norm(b.v[tri].mean(axis=1) - a, axis=1) < .4) & ((b.v[tri].mean(axis=1) - a) @ way > 0.)]
    skin = g.Skin(b.v, tri)
    one = next(p for p in pieces if p.name == band)
    turn = np.linspace(-np.pi, np.pi, 64, endpoint=False)
    out = first * np.cos(turn)[:, None] + second * np.sin(turn)[:, None]
    d = one.v - a
    where = np.arctan2(d @ second, d @ first)                     # the edge may run at a slant
    end = np.array([(d @ way)[abs((where - q + np.pi) % (2. * np.pi) - np.pi) < .2].max() for q in turn])
    end = (np.roll(end, 1) + end + np.roll(end, -1)) / 3.
    back = np.linspace(over, 0., 12)                              # metres behind the edge
    # How far the sleeve and the inner side of the band stand from the axis, along the edge and round it.
    face = np.asarray(one.faces)
    ring = g.Skin(one.v, np.concatenate((face[:, :3], face[face[:, 3] >= 0][:, [0, 2, 3]])))
    size = lambda s, t, start, sign: np.linalg.norm(s.ray(a + t[:, None] * way + out * start, out * sign, .12)[0] - a - t[:, None] * way, axis=1)
    sleeve = np.array([size(skin, end - q, .12, -1.) for q in back])
    inner = np.array([size(ring, end - max(q, .0015), .0, 1.) for q in back])
    room = np.where(np.isfinite(inner) & np.isfinite(sleeve), inner - sleeve - lift, 0.)
    near = lambda q: np.minimum.reduce([*(np.roll(q, k, 1) for k in range(-3, 4)), np.r_[q[1:], q[-1:]], np.r_[q[:1], q[:-1]]])      # it has few corners and runs straight between them
    down = np.clip(near(room), 0., None)
    for _ in range(2):
        down = np.minimum(np.clip(room, 0., None), .5 * down + .25 * (np.roll(down, 1, 1) + np.roll(down, -1, 1)))
    down *= g.step(over, .3 * over, back)[:, None]
    down = np.c_[down, down[:, :1]]
    for p in pieces:
        d = p.v - a
        t, x, y = d @ way, d @ first, d @ second
        k = np.clip((np.arctan2(y, x) + np.pi) / (2. * np.pi) * 64., 0., 63.999)
        k0 = k.astype(int)
        v = k - k0
        i = np.clip((over - ((1. - v) * end[k0] + v * np.roll(end, -1)[k0] - t)) / (back[0] - back[1]), 0., len(back) - 1.001)
        i0 = i.astype(int)
        u = i - i0
        less = (1. - u) * ((1. - v) * down[i0, k0] + v * down[i0, k0 + 1]) + u * ((1. - v) * down[i0 + 1, k0] + v * down[i0 + 1, k0 + 1])
        p.v = p.v - (first * x[:, None] + second * y[:, None]) / np.maximum(np.hypot(x, y), 1e-6)[:, None] * less[:, None]
        if p.near is not None:
            p.near = p.v[:len(p.near)].copy()
    print(f'SEAT RIM {band}: its edge goes down by {1000. * np.median(down[-2]):.0f} mm, at most {1000. * down.max():.0f}', flush=True)


def line_mouth(w, name, at, way, colour, back=.008, inset=.0006, bulge=.004, dark=.45, thick=.0012, columns=44, tile='Hemp'):
    """Close the mouth of a sculpted sleeve with a clean lining just behind its hem. The web of the old sculpt lay open there, with a hole.

    at: the middle of the mouth in the bind pose. way: the direction out of the sleeve, square to the mouth. back: metres into the sleeve at
    which its outline is taken. inset: metres the lining stays inside of that. bulge: metres it comes forward at the hand, so that the line between the two runs
    evenly. dark: share of the colour that is left at the hand.
    """
    b = w.body
    at, way = np.asarray(at, 'd'), g.unit(np.asarray(way, 'd'))
    first = g.unit(np.cross(way, [0., 0., 1.]))
    second = np.cross(way, first)
    turn = np.linspace(-np.pi, np.pi, columns, endpoint=False)
    out = first * np.cos(turn)[:, None] + second * np.sin(turn)[:, None]
    middle = b.v[b.tri].mean(axis=1)
    near = np.linalg.norm(middle - at, axis=1) < .10
    skin = g.Skin(b.v, b.tri[near & ~b.gone], b.w)
    hit = skin.ray(at - way * back + out * .075, -out, .075)[0]
    size = np.linalg.norm(hit - at + way * back, axis=1)
    seen = np.isfinite(size)
    size = np.interp(turn, turn[seen], size[seen], period=2. * np.pi)
    for _ in range(3):
        size = np.minimum(size, .5 * size + .25 * (np.roll(size, 1) + np.roll(size, -1)))
    share = np.array([1., .88, .76, .64, .52])
    p = at + (share[:, None] * (size - inset))[..., None] * out
    p = p + (bulge * g.step(1., .62, share))[:, None, None] * way
    dye = g.paint(p, colour, 5, mottle=.05).reshape(len(share), columns, 4)
    dye[..., :3] *= g.lerp(dark, 1., g.step(.55, 1., share))[:, None, None]
    piece = g.ring_sheet(name, tile, p, dye, thick, wear=0.)
    ties = skin.weigh(at - way * back + size[:, None] * out)
    w.add(g.spread_ring(piece, np.repeat(ties[None], len(share), axis=0)))
    print(f'LINE MOUTH {name}: {2000. * size.min():.0f} to {2000. * size.max():.0f} mm wide', flush=True)


OWN = {'hang_free': hang_free, 'seat_rim': seat_rim, 'line_mouth': line_mouth, 'press_limb': press_limb, 'smooth_rim': smooth_rim, 'even_weave': even_weave, 'pulled': pulled, 'order': order}
