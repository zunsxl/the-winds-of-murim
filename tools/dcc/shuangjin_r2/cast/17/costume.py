"""Steps of 17's own. First: the rim of the sculpted right sleeve bends into the cuff, where it shows beside the thumb."""
import numpy as np

import costume_shell as shell
import garment as g


def sleeve_rim(w, side='r', along=(.092, .140), at=(-.463, -.070, 1.061), wide=40., under=.0025):
    """Lay the inward bent rim of a sleeve against the outer cloth. Points move outward, no face goes.

    along: metres from the elbow. at: a place on the rim, in the bind pose. wide: degrees round the arm to both sides of it.
    """
    b = w.body
    elbow, wrist = b.joint('lowerarm_' + side), b.joint('hand_' + side)
    axis = g.unit(wrist - elbow)
    first = np.array(at) - elbow
    first = g.unit(first - axis * (first @ axis))
    second = np.cross(axis, first)
    d = b.v - elbow
    far, x, y = d @ axis, d @ first, d @ second
    radius, angle = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    sleeve = (b.arm > .5) & (b.share('hand', 'thumb', 'index') < .5) & (radius < .11) & (radius > .045)
    mine = np.flatnonzero(sleeve & (far > along[0]) & (far < along[1]) & (abs(angle) < wide))
    out = np.zeros(len(b.v))
    for k in mine:
        beside = sleeve & (abs(angle - angle[k]) < 7.) & (abs(far - far[k]) < .012)
        out[k] = max(radius[beside].max() - under - radius[k], 0.) * g.step(wide, .6 * wide, abs(angle[k]))
    v = b.v + ((x[:, None] * first + y[:, None] * second) / np.maximum(radius, 1e-6)[:, None]) * out[:, None]
    b.reshape(v)
    print(f'SLEEVE RIM {side}: {(out > 1e-4).sum()} points, at most {1000. * out.max():.1f} mm outward', flush=True)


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
        k, y = g.step(reach, .4 * reach, np.linalg.norm(home[:count] - at, axis=1))[:, None], x[:count].copy()
        for _ in range(60):
            y += .6 * k * (mean(y) - y)
        go = y - x[:count]
        x[:count] += go * np.minimum(1., .010 / np.maximum(np.linalg.norm(go, axis=1), 1e-9))[:, None]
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
    if not free.any() or free.sum() > 7000:
        return None
    if free.all():                                              # a whole sleeve lies on a cloth of its own: one point holds it in place
        free[0] = False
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


def lay_sleeves(w, name, rounds=40):
    """Lay the weave of a shell's sleeves out along the arm again, open along the underside, where the cut has left them a closed ring
    and the thread ran in circles. Only sleeves that are off by more than a third get it. No point moves.
    """
    piece, count = w.named(name)[0], len(w.shells[name]['v'])
    v, faces, uv = np.asarray(piece.v, 'd'), np.asarray(piece.faces), np.asarray(piece.uv, 'd').copy()
    mine = np.flatnonzero((faces[:, :3] < count).all(axis=1) & (faces[:, 3] < 0))
    tri, flat = faces[mine][:, :3], uv[mine][:, :3]
    _, corner = np.unique(np.concatenate((tri.reshape(-1, 1), flat.reshape(-1, 2).round(6)), axis=1), axis=0, return_inverse=True)
    corner = corner.reshape(tri.shape)
    part = np.arange(corner.max() + 1)
    while True:                                                 # the panels: what hangs together in the weave
        low, least = part.copy(), part[corner].min(axis=1)
        for k in range(3):
            np.minimum.at(low, corner[:, k], least)
        if (low == part).all():
            break
        part = low
    panel = part[corner[:, 0]]
    s, turn, _ = shell._arm(w, v[:count])
    a, b, c = v[tri].transpose(1, 0, 2)
    real = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    size = np.maximum(np.linalg.norm(b - a, axis=1), 1e-9)
    run, high = g.dot(c - a, b - a) / size, np.maximum(real / size, 1e-9)

    def scale(q):
        """The coarsest and the finest direction of the weave, and which way round it lies."""
        first = (q[:, 1] - q[:, 0]) / size[:, None]
        second = ((q[:, 2] - q[:, 0]) - first * run[:, None]) / high[:, None]
        total, twist = g.dot(first, first) + g.dot(second, second), first[:, 0] * second[:, 1] - first[:, 1] * second[:, 0]
        root = np.sqrt(np.maximum(total ** 2 - 4. * twist ** 2, 0.))
        return np.sqrt((total + root) / 2.), np.sqrt(np.maximum((total - root) / 2., 0.)), np.sign(twist)

    def mean_off(q, k):
        wide, fine, _ = scale(q)
        return float((np.log(np.maximum(wide, 1e-3) / np.maximum(fine, 1e-3)) @ (real * k)) / real[k].sum())

    side = np.sign(scale(flat)[2] @ real)
    for k in np.unique(panel):
        own = panel == k
        if real[own].sum() < .02 or np.median(s[tri[own]]) < .06 or np.ptp(turn[tri[own]]) < 5. or mean_off(flat, own) < np.log(1.33):
            continue
        t = tri[own]
        angle = turn[t]
        angle = np.where((np.ptp(angle, axis=1) > np.pi)[:, None] & (angle < 0.), angle + 2. * np.pi, angle)
        wide = real[own].sum() / 2. / np.ptp(s[t])               # how much cloth goes round the arm
        q = np.stack((angle * wide / (2. * np.pi), s[t]), axis=2)
        new = flat.copy()
        new[own] = q
        if scale(new)[2][own] @ real[own] * side < 0.:
            q[..., 0] *= -1.
        # Relax it: every triangle finds its true size, neighbours stay together, the seam stays open.
        key = np.concatenate((t.reshape(-1, 1), q.reshape(-1, 2).round(6)), axis=1)
        _, first, ids = np.unique(key, axis=0, return_index=True, return_inverse=True)
        p = _relax(q.reshape(-1, 2)[first], ids.reshape(-1, 3), t, v, np.full(len(t), side), real[own], 1., real[own] > 1e-9, np.ones(len(t), bool), rounds)
        new[own] = q
        best = mean_off(new, own)
        if p is not None:
            loose = new.copy()
            loose[own] = p[ids.reshape(-1, 3)]
            if mean_off(loose, own) < best and (scale(loose)[2][own] * side < 0.).sum() <= (scale(new)[2][own] * side < 0.).sum():
                new, best = loose, mean_off(loose, own)
        print(f'LAY SLEEVES {name}: {own.sum()} triangles, coarsest to finest {np.exp(mean_off(flat, own)):.2f} before, {np.exp(best):.2f} now, '
              f'{int((scale(new)[2][own] * side < 0.).sum())} turned', flush=True)
        flat = new
    uv[mine[:, None], np.arange(3)[None]] = flat
    uv[mine, 3] = flat[:, 2]
    piece.uv = uv



def cuff_ring(w, name, side, at, up, colour, tile='Linen', wide=.015, thick=.0026, floor=.014, columns=56, seed=171):
    """A turned hem round the open mouth of a sculpted cuff: one closed ring with a rolled lip, and a lining that runs down to the arm
    and covers the ragged line where the skin begins. The hems of hands.py look for that mouth beside a sleeve, which a jacket over it
    has taken away.

    at, up: middle of the mouth in the bind pose and the way from there up the arm. floor: metres that the lining goes down.
    """
    b = w.body
    at, up = np.array(at, 'd'), g.unit(np.array(up, 'd'))
    arm = (b.share('hand', 'lowerarm', 'upperarm', tail='_' + side)[b.tri] > .4).all(axis=1)
    skin = g.Skin(b.v, b.tri[arm], b.w)                          # with the faces that the jacket hides
    first = g.unit(np.array((0., -1., 0.)) + up * up[1])
    turn = np.arange(columns) * 2. * np.pi / columns
    way = np.cos(turn)[:, None] * first + np.sin(turn)[:, None] * np.cross(up, first)
    high = np.arange(-.022, .0301, .001)

    def soft(a, waves):
        f = np.fft.rfft(a)
        f[waves + 1:] = 0.
        return np.fft.irfft(f, columns)

    o = np.broadcast_to(at + high[:, None, None] * up + .12 * way, (len(high), columns, 3))
    hit = skin.ray(o.reshape(-1, 3), np.tile(-way, (len(high), 1)), .12)[0].reshape(o.shape)
    outside = g.dot(hit - at, way)
    full = np.nanmedian(outside[high > .010], axis=0)            # how wide the cuff stands behind its mouth
    cloth = np.nan_to_num(outside) > full - .010
    start = np.array([high[np.flatnonzero(~cloth[:, c] & (high < .012)).max(initial=0) + 1] for c in range(columns)])
    edge = soft(start, 3)
    edge = edge - np.clip(np.percentile(edge - start, 95), 0., .003) - .0010
    row = lambda s: np.array([np.interp(s[c], high, outside[:, c]) for c in range(columns)])
    lip = soft(np.maximum(row(edge + .005), row(edge + .009)), 7)
    lip = np.maximum(lip, soft(row(edge + .003), 7))
    top = edge + wide
    ends = np.maximum(soft(row(top), 14), row(top))
    from_arm = np.array([np.nanmax(outside[high < edge[c] - .002, c][-6:]) for c in range(columns)])
    # The sculpted cuff is up to 2 cm thick. Its inside goes out against the outside, so that the rim is as thin as cloth.
    q = b.v - at
    s, x, y = q @ up, q @ way[0], q @ way[columns // 4]
    r, c = np.hypot(x, y), np.arctan2(y, x) % (2. * np.pi) / (2. * np.pi) * columns
    near = np.flatnonzero(np.isin(np.arange(len(q)), b.tri[arm]) & (s > -.012) & (s < floor + .014) & (r < .11))
    around = lambda a: np.interp(c[near], np.arange(columns + 1), np.r_[a, a[0]])
    out = np.array([np.interp(max(k, low), high, outside[:, int(j) % columns]) for k, j, low in zip(s[near], c[near].round(), around(edge + .003))])
    goal, bare = np.minimum(out, around(lip)) - .0022, around(from_arm)
    inside = (s[near] > around(edge) - .002) & (r[near] > bare + .22 * (goal - bare)) & (r[near] < goal)
    push = np.where(inside, goal - r[near], 0.)
    flat = q[near] - s[near][:, None] * up
    v = b.v.copy()
    v[near] += flat / np.maximum(r[near], 1e-6)[:, None] * push[:, None]
    b.reshape(v)
    pushed, cloth = np.zeros(len(v), bool), np.zeros(len(v), bool)
    pushed[near[inside]], cloth[near[r[near] >= goal]] = True, True
    under = arm & pushed[b.tri].any(axis=1) & (~cloth[b.tri].any(axis=1) | (pushed[b.tri].sum(axis=1) > 1))
    b.gone |= under                                              # behind the lining
    inner = np.maximum(lip - .0058, from_arm + .0012)
    rows = [(top + .0012, ends - .0010), (top, ends + .55 * thick)]
    for t in (.72, .46, .22):
        s = g.lerp(edge, top, t)
        rows.append((s, np.maximum(g.lerp(lip, ends, g.step(.15, .8, t)), row(s) + .0002) + thick))
    mid = .5 * (lip + thick + inner - .8 * thick)
    rows += [(edge + .8 * thick, lip + thick), (edge + .15 * thick, lip + .75 * thick), (edge - .25 * thick, mid),
             (edge + .15 * thick, inner - .6 * thick), (edge + .9 * thick, inner - .8 * thick), (edge + .6 * floor, inner - .8 * thick),
             (edge + floor, g.lerp(inner - .8 * thick, from_arm, .35)), (edge + floor + .002, from_arm - .003)]
    p = np.stack([at + s[:, None] * up + r[:, None] * way for s, r in rows])
    n = len(rows)
    u = np.r_[0., np.cumsum(np.linalg.norm(np.roll(p[4], -1, axis=0) - p[4], axis=1))]
    v = g.lengths(p).mean(axis=1)
    dye = g.paint(p, colour, seed, mottle=.07).reshape(n, columns, 4)
    dye[..., :3] *= np.array([1.] * 8 + [.92, .75, .42, .24, .2])[:, None, None]
    dye[..., 3] = np.clip(np.array([0, .02, .02, .03, .06, .22, .42, .40, .2, .05, 0, 0, 0])[:, None] * (1. + .9 * g.noise(p, .02, seed + 3)), 0., 1.)
    j, c = np.divmod(np.arange((n - 1) * columns), columns)
    faces = g.grid_faces(n, columns, 0, True)
    uv = np.stack((np.stack((u[c], u[c + 1], u[c + 1], u[c]), axis=1), np.stack((v[j], v[j], v[j + 1], v[j + 1]), axis=1)), axis=-1)
    i, k, q = p.reshape(-1, 3)[faces[2 * columns, [0, 1, 3]]]
    if np.cross(k - i, q - i) @ way[0] < 0.:
        faces, uv = faces[:, [0, 3, 2, 1]], uv[:, [0, 3, 2, 1]]
    piece = g.Piece(name, tile, p.reshape(-1, 3), faces, uv, dye.reshape(-1, 4), kind='hem')
    hold = skin.weigh(p[3])                                      # cloth, lip and lining go with the cuff, the hidden end with the arm
    weights = np.stack([skin.weigh(q) if k < 3 or k == n - 1 else hold for k, q in enumerate(p)])
    piece.w = weights.reshape(-1, weights.shape[-1])
    w.pieces.append(piece)
    print(f'CUFF RING {name}: mouth {1000. * start.min():.0f} to {1000. * start.max():.0f} mm, lip {1000. * lip.min():.0f} to '
          f'{1000. * lip.max():.0f} mm, lining {1000. * (lip - inner).min():.0f} to {1000. * (lip - inner).max():.0f} mm inside it, '
          f'{1000. * (inner - from_arm).min():.0f} mm off the arm at least', flush=True)

OWN = {'cuff_ring': cuff_ring, 'lay_sleeves': lay_sleeves, 'even_weave': even_weave, 'sleeve_rim': sleeve_rim, 'pulled': pulled, 'order': order}
