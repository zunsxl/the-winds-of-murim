"""Steps that several people of the cast share: layers in order, pulled folds, an even weave. For cast/<NN>/costume.py, which names them in OWN."""
import numpy as np

import garment as g


def triangles(piece):
    q = np.asarray(piece.faces)
    return np.concatenate((q[:, :3], q[q[:, 3] >= 0][:, [0, 2, 3]]))


def place(piece, v):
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
                v.append(b.move(p.v, g.dense(p.w), pose)), tri.append(triangles(p) + count)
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
        place(piece, b.unpose(x + shift[every], table, poses[0]))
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
        place(piece, b.unpose(x, table, poses[0]))


class Held:
    """A shell, a hanging sheet or the old sculpt ('body') in a pose, with the steps that press folds into its outer side.

    first: its points in the pose, x: the same with hard bumps evened out, n: soft normals.
    """

    def __init__(self, w, name, pose):
        b = w.body
        self.w, self.b, self.name, self.pose, self.body = w, b, name, pose, name == 'body'
        if self.body:
            self.piece, self.shell = None, None
            self.home, self.table, self.tri, self.count = b.v, b.w, b.tri[~b.gone], len(b.v)
        else:
            self.piece, self.shell = w.named(name)[0], getattr(w, 'shells', {}).get(name)
            self.home, self.table, tri = np.asarray(self.piece.v, 'd'), g.dense(self.piece.w), triangles(self.piece)
            self.count = len(self.shell['v']) if self.shell else np.prod(self.piece.notes['grid'][:2])
            self.tri = tri[(tri < self.count).all(axis=1)]
        self.first = b.move(self.home, self.table, pose)[:self.count].copy()
        self.x = self.first.copy()
        self.edges = g.edges_of(self.tri)
        self.near = np.maximum(np.bincount(self.edges.ravel(), minlength=self.count), 1)[:, None]
        self.n = b.vertex_normals(self.first, self.tri)
        for _ in range(6):
            self.n = g.unit(.5 * self.n + .5 * self.mean(self.n))

    def mean(self, q):
        """The mean of each point's neighbours."""
        e = self.edges
        return np.stack([np.bincount(e[:, 0], q[e[:, 1], k], self.count) + np.bincount(e[:, 1], q[e[:, 0], k], self.count) for k in range(q.shape[1])], axis=1) / self.near

    def soften(self, soft, most=.010, wide=False, straight=False):
        """Even out hard bumps. soft: [x, y, z, reach] in the bind pose. most: metres a point may go. wide: more rounds for wide places and
        a sharper rim. straight: only in or out along the normal."""
        for *at, reach in soft:
            k, y = g.step(reach, (.15 if wide else .4) * reach, np.linalg.norm(self.home[:self.count] - at, axis=1))[:, None], self.x.copy()
            for _ in range(int(60 * max(1., (reach / .07) ** 2)) if wide else 60):
                y += .6 * k * (self.mean(y) - y)
            go = y - self.x
            if straight:
                go = self.n * g.dot(go, self.n)[:, None]
            self.x += go * np.minimum(1., most / np.maximum(np.linalg.norm(go, axis=1), 1e-9))[:, None]

    def ridges(self, pulls, fold):
        """How far the cloth rises in the folds of `pulls`, and how far it sinks beside them.

        fold(q, rng, at, d, sign, long, facing) gives both for one ridge of the pull q. at: 0 to 1 along it, d: metres from its line,
        sign: on which side of it, long: its length, facing: 0 where the cloth looks the other way.
        """
        x, n, skin = self.x, self.n, g.Skin(self.x, self.tri)
        up, down = np.zeros(self.count), np.zeros(self.count)
        for q in pulls:
            a, c = (x[np.linalg.norm(self.home[:self.count] - np.asarray(q[k], 'd'), axis=1).argmin()] for k in ('at', 'to'))
            rng, many = np.random.default_rng(q.get('seed', 1)), q.get('count', 3)
            side = g.unit(np.cross(n[np.linalg.norm(x - (a + c) / 2., axis=1).argmin()], c - a))
            for k in range(many):
                line = _ridge_line(skin, q, a, c, side, (k + .5) / many - .5, many, rng)
                look = np.flatnonzero(((x > line.min(axis=0) - .08) & (x < line.max(axis=0) + .08)).all(axis=1))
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
                facing = g.step(-.1, .3, g.dot(n[look], n[look[d.argmin()]]) + .3)
                rise, sink = fold(q, rng, at, d, sign, g.lengths(line)[-1], facing)
                up[look], down[look] = np.maximum(up[look], rise), np.maximum(down[look], sink)
        return up, down

    def hold_down(self, over, up, down):
        """Let the ridges `up` die out under the pieces that lie on the cloth."""
        for one in self.w.named(list(over)) if over else ():
            q = self.b.move(one.v, g.dense(one.w), self.pose)
            for part in np.array_split(np.flatnonzero(up + down > 1e-5), 12):
                if len(part):
                    up[part] *= g.step(.004, .022, np.linalg.norm(self.x[part, None] - q[None], axis=2).min(axis=1))

    def keep_still(self, still):
        """0 to 1: how far each point may move beside the sewn pieces `still`. The evened bumps go back by as much."""
        calm = np.ones(self.count)
        for one in self.w.named(list(still)) if still else ():
            q = self.b.move(one.v, g.dense(one.w), self.pose)
            for part in np.array_split(np.arange(self.count), self.count // 400 + 1):
                calm[part] = np.minimum(calm[part], g.step(.030, .055, np.linalg.norm(self.x[part, None] - q[None], axis=2).min(axis=1)))
        self.x = self.first + (self.x - self.first) * calm[:, None]
        return calm

    def press(self, high, along, shade, give=False):
        """Set the folds, `high` metres along the normals, and take the pieces `along` with them. give: the body under a crease gives way."""
        b = self.b
        if self.body:
            high = high * (~b.head & (b.neck < .3))
        move = self.x + self.n * high[:, None] - self.first
        if self.body:
            b.reshape(b.unpose(self.first + move, self.table, self.pose))
        elif give:
            self._give_way(move)
        for one in self.w.named(([] if self.body else [self.name]) + list(along)):
            self._follow(one, move)
        if not self.body:
            self._shade(high, shade)
        print(f'PULLED {self.name}: {(abs(high) > 3e-4).sum()} points, {1000. * high.max():.1f} mm up, {1000. * -high.min():.1f} mm down', flush=True)

    def _give_way(self, move):
        b, first, n = self.b, self.first, self.n
        inward = np.maximum(-g.dot(move, n), 0.)
        if inward.max() <= 5e-4:
            return
        q, in_ = b.move(b.v, b.w, self.pose), np.flatnonzero(inward > 5e-4)
        near = np.flatnonzero(~b.head & (b.neck < .3) & (q > first[in_].min(axis=0) - .03).all(axis=1) & (q < first[in_].max(axis=0) + .03).all(axis=1))
        give = np.zeros_like(q)
        for part in np.array_split(near, len(near) // 300 + 1):
            far = np.linalg.norm(q[part, None] - first[None], axis=2)
            i = far.argmin(axis=1)
            give[part] = -n[i] * (inward[i] * g.step(.030, .012, far[np.arange(len(part)), i]))[:, None]
        b.reshape(b.unpose(q + give, b.w, self.pose))

    def _follow(self, one, move):
        """The outer cloth moves by `move`, every other point with the three places nearest to it."""
        b, table = self.b, g.dense(one.w)
        q = b.move(one.v, table, self.pose)
        shift = np.empty_like(q)
        same = self.count if one.name == self.name else 0
        shift[:same] = move[:same]
        rest = np.arange(same, len(q))
        for part in np.array_split(rest, len(rest) // 300 + 1):
            far = np.linalg.norm(q[part, None] - self.first[None], axis=2)
            i = np.argpartition(far, 3, axis=1)[:, :3]
            k = 1. / np.maximum(np.take_along_axis(far, i, axis=1), 1e-4)
            shift[part] = np.einsum('nk,nkx->nx', k / k.sum(axis=1, keepdims=True), move[i])
        place(one, b.unpose(q + shift, table, self.pose))

    def _shade(self, high, shade):
        """Creases a little darker, ridges a little paler. A shell's own record follows the new places."""
        piece, made, count = self.piece, self.shell, self.count
        tone = 1. - shade * np.clip(-high / max(-high.min(), 1e-6), 0., 1.) + .25 * shade * np.clip(high / max(high.max(), 1e-6), 0., 1.)
        piece.dye[:count, :3] *= tone[:, None]
        if made:
            made['v'], made['n'] = piece.v[:count].copy(), self.b.vertex_normals(piece.v[:count], self.tri)
            made['skin'] = g.Skin(made['v'], made['tri'], made['w'])


def _ridge_line(skin, q, a, c, side, s, many, rng):
    """The line of one ridge on the cloth, from beside a towards c, a little bent. s: its place among its neighbours, -.5 to .5."""
    start = a + side * (s * q.get('base', .02) + rng.uniform(-.1, .1) * q.get('base', .02) / many)
    end = c + side * (s * q.get('spread', .1) + rng.uniform(-.2, .2) * q.get('spread', .1) / many)
    end = start + (end - start) * rng.uniform(.62, 1.)
    t = np.linspace(0., 1., 25)[:, None]
    line = start + (end - start) * t + side * np.sin(np.pi * t) * rng.uniform(-.07, .07) * np.linalg.norm(end - start)
    line = skin.nearest(line)[0]
    for _ in range(3):
        line[1:-1] = .25 * line[:-2] + .5 * line[1:-1] + .25 * line[2:]
    return line


def _creased(q, rng, at, d, sign, long, facing):
    """A ridge for Held.ridges(). One flank falls steeply into a narrow crease, the other runs out softly."""
    wide = q.get('wide', .014) * (.8 + .5 * at)
    s = d * sign * rng.choice((-1., 1.)) / wide
    env = q.get('high', .006) * rng.uniform(.7, 1.) * g.step(0., min(.18, .02 / max(long, .02)), at) * g.step(1., .45, at)
    return env * facing * np.exp(-(s / np.where(s > 0., .7, 1.35)) ** 2), .75 * env * facing * np.exp(-((s - 1.45) / .55) ** 2)


def pulled(w, name, pulls, along=(), over=(), pose='stance', shade=.20, most=.016, soft=(), still=(), wide_soft=False):
    """Folds that start where cloth is held, at a strap, a sash, an armpit or an elbow, and widen and die out on their way.

    pulls: {"at": [x, y, z] in the bind pose, "to": [x, y, z], "count", "base": metres over which they start side by side, "spread": the
    same at their far end, "high": height in metres, "wide": half width of a ridge, "seed"}. name: a shell or a hanging sheet, or
    'body' for old sculpted cloth. along: stitches, patches and collars that go with it. over: pieces that lie on it and hold it down.
    still: sewn collars and cuffs. Nothing within 3 cm of them moves.
    wide_soft: wide places in `soft` take more rounds to come out even, have a sharper rim and may move by `most`, not by 10 mm.
    soft: [x, y, z, reach], places where a hard bump of the sculpt is evened out first, by at most a centimetre.
    """
    cloth = Held(w, name, pose)
    cloth.soften(soft, most if wide_soft else .010, wide=wide_soft)
    up, down = cloth.ridges(pulls, _creased)
    cloth.hold_down(over, up, down)
    high = np.clip(up - down * g.step(.8, .2, up / np.maximum(up + down, 1e-6)), -most, most)
    high = np.maximum(high, cloth.mean(high[:, None])[:, 0] - .45 * most)         # no hole where two creases meet
    high = .75 * high + .25 * cloth.mean(high[:, None])[:, 0]
    high *= cloth.keep_still(still)
    cloth.press(high, along, shade, give=True)


def region_of(corner, region, inside, points):
    """The points of the weave under the triangles `region`, these triangles by them, and which are free: not on the rim of `inside`."""
    rim = np.zeros(points, bool)
    rim[corner[~inside]] = True
    ids, t = np.unique(corner[region], return_inverse=True)
    return ids, t.reshape(-1, 3), ~rim[ids]


def lay_out(home, t, free, corners, drawn, true, rounds):
    """All points of a weave with the free ones laid out again in their true size, and the side that each triangle faces.

    home: where the points lie now. corners: the triangles t on the cloth. drawn: their signed area in the weave.
    """
    # Each triangle laid flat in its true size, then turned to fit: as rigid as possible.
    a, b, c = corners.transpose(1, 0, 2)
    x = np.linalg.norm(b - a, axis=1)
    e = (b - a) / x[:, None]
    along = g.dot(c - a, e)
    up = np.linalg.norm(c - a - along[:, None] * e, axis=1)
    part = np.arange(len(home))                                 # each piece of weave faces its own way
    for _ in range(len(home)):
        low = part.copy()
        for k in range(3):
            np.minimum.at(low, t[:, k], part[t].min(axis=1))
        if (low == part).all():
            break
        part = low
    side = np.sign(np.bincount(part[t[:, 0]], drawn, len(home)))[part[t[:, 0]]]
    lay = true * np.stack((np.zeros((len(x), 2)), np.stack((x, 0. * x), axis=1), np.stack((along, abs(up) * side), axis=1)), axis=1)
    m = np.zeros((len(home), len(home)))
    pairs = ((0, 1, 2), (1, 2, 0), (2, 0, 1))
    weight = []
    for i, j, k in pairs:
        p1, p2 = lay[:, i] - lay[:, k], lay[:, j] - lay[:, k]
        cot = np.clip(g.dot(p1, p2) / np.maximum(abs(p1[:, 0] * p2[:, 1] - p1[:, 1] * p2[:, 0]), 1e-12), .05, 5.)
        weight.append(cot)
        for q, r, sign in ((i, i, 1.), (j, j, 1.), (i, j, -1.), (j, i, -1.)):
            np.add.at(m, (t[:, q], t[:, r]), sign * cot)
    q = home.copy()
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
    return q, side


def relax(p, corner, tri, v, drawn, real, true, mask, part_, rounds, whole=False):
    """The points p of a weave with one region laid out again, as rigid as possible. Its rim stays. None where it has no inside."""
    region, p = np.flatnonzero(mask), p.copy()
    ids, t, free = region_of(corner, region, part_, len(p))
    if not free.any() or free.all() and not whole or free.sum() > (7000 if whole else 2500):
        return None
    if free.all():                                              # a whole sleeve lies on a cloth of its own: one point holds it in place
        free[0] = False
    p[ids] = lay_out(p[ids], t, free, v[tri[region]], drawn[region], true, rounds)[0]
    return p


class Weave:
    """The weave of a piece as a net of its own. p: its points, each a point of the cloth on one side of a seam. corner: its triangles
    by these points, tri: the same by the points of the cloth. outer: the triangles that count, not turned hems.
    near: [x, y, z, reach] in the bind pose, only there."""

    def __init__(self, w, name, near=None):
        self.piece = w.named(name)[0]
        self.v, faces, self.uv = np.asarray(self.piece.v, 'd'), np.asarray(self.piece.faces), np.asarray(self.piece.uv, 'd').copy()
        quad = faces[:, 3] >= 0
        self.tri = np.concatenate((faces[:, :3], faces[quad][:, [0, 2, 3]]))
        self.owner = np.r_[np.arange(len(faces)), np.flatnonzero(quad)]
        self.slot = np.concatenate((np.tile([0, 1, 2], (len(faces), 1)), np.tile([0, 2, 3], (int(quad.sum()), 1))))
        flat = self.uv[self.owner[:, None], self.slot]
        _, corner = np.unique(np.concatenate((self.tri.reshape(-1, 1), flat.reshape(-1, 2).round(6)), axis=1), axis=0, return_inverse=True)
        self.corner = corner.reshape(self.tri.shape)
        shell = getattr(w, 'shells', {}).get(name)
        self.outer = (self.tri < (len(shell['v']) if shell else len(self.v))).all(axis=1)
        if near is not None:
            self.outer &= np.linalg.norm(self.v[self.tri].mean(axis=1) - near[:3], axis=1) < near[3]
        self.p = np.zeros((self.corner.max() + 1, 2))
        self.p[self.corner.ravel()] = flat.reshape(-1, 2)

    def scale(self, p):
        """Signed area in the weave p, its coarsest and finest direction and the area on the cloth, for each triangle."""
        a, b, c = self.v[self.tri].transpose(1, 0, 2)
        x, y, z = p[self.corner].transpose(1, 0, 2)
        real = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        drawn = (y - x)[:, 0] * (z - x)[:, 1] - (y - x)[:, 1] * (z - x)[:, 0]
        size = np.maximum(np.linalg.norm(b - a, axis=1), 1e-9)
        run = g.dot(c - a, b - a) / size
        high = np.maximum(real / size, 1e-9)
        first = (y - x) / size[:, None]
        second = ((z - x) - first * run[:, None]) / high[:, None]
        total, twist = g.dot(first, first) + g.dot(second, second), abs(first[:, 0] * second[:, 1] - first[:, 1] * second[:, 0])
        root = np.sqrt(np.maximum(total ** 2 - 4. * twist ** 2, 0.))
        return drawn, np.sqrt((total + root) / 2.), np.sqrt(np.maximum((total - root) / 2., 0.)), real

    def grown(self, some, count):
        """The triangles `some` with `count` rings of neighbours."""
        some = some.copy()
        for _ in range(count):
            touch = np.zeros(len(self.p), bool)
            touch[self.corner[some]] = True
            some |= touch[self.corner].any(axis=1) & self.outer
        return some

    def wear(self, p):
        """Give the piece the weave p."""
        self.uv[self.owner[:, None], self.slot] = p[self.corner]
        self.piece.uv = self.uv


def even_weave(w, name, least=.5, most=2., rings=(4, 7, 2), rounds=60, near=None, whole=False):
    """Relax the weave where the cut has drawn it out: the UVs of a small region find their true size again. No point moves.

    A triangle whose weave runs below `least` or above `most` times the median of its piece starts a region, some rings of neighbours
    take a share. Every spot is cured by itself, and one that would turn a triangle over stays as it is. rings: the widths that are tried. Only the outer cloth counts, not turned hems. near: [x, y, z, reach] in the bind pose, only there. The rim of the region keeps its UVs, so no seam opens.
    """
    cloth = Weave(w, name, near)
    p, v, tri, corner, outer = cloth.p, cloth.v, cloth.tri, cloth.corner, cloth.outer
    drawn, wide, fine, real = cloth.scale(p)
    true = np.median(np.sqrt(wide * fine)[outer & (real > 1e-7)])
    bad = ((fine < least * true) | (wide > most * true)) & (real > 1e-7) & outer
    if not bad.any():
        return print(f'EVEN WEAVE {name}: nothing to do', flush=True)
    off = lambda x, y, r: float((((y < least * true) | (x > most * true)) & outer & r) @ real) * 5e3      # cm2
    before, spots, cured = off(wide, fine, outer), 0, 0

    wide_ = np.flatnonzero(cloth.grown(bad, 2))                 # spots that lie within a few rings of each other are one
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
            part_ = cloth.grown(one, width)
            q = relax(p, corner, tri, v, drawn, real, true, part_ & (real > 1e-9), part_, rounds, whole)
            if q is None:
                continue
            now, wide2, fine2, _ = cloth.scale(q)
            if not ((np.sign(now) != np.sign(drawn)) & part_).any() and off(wide2, fine2, part_) < .5 * off(wide, fine, part_):
                p, wide, fine, cured = q, wide2, fine2, cured + 1
                break
    cloth.wear(p)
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


def cut_slivers(w, name, places, radius=.012):
    """Cut the narrow folded slivers of a shell's edge that stand between its collar and the neck. places: [x, y, z] in the bind pose.

    They lie on the inner side of the collar, which covers whatever else goes there.
    """
    piece = w.named(name)[0]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    middle = piece.v[ids].mean(axis=1)
    gone = np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'CUT SLIVERS {name}: {gone.sum()} faces', flush=True)


def tuck_legs(w, legs, bands, high, gap=.003, pose='stance'):
    """Tuck the end of finished trouser legs into the wraps: below the wrap tops, and further down inside the sculpted wrap, where they
    came through in teeth. high: only below this height in the bind pose."""
    b = w.body
    own = b.leg[b.tri].min(axis=1) > .5
    low = b.tri[own & ~b.gone & (b.v[b.tri][..., 2].max(axis=1) < high)]
    covers = [g.Skin(b.move(b.v, b.w, pose), low)]
    for name in bands:
        band = w.named(name)[0]
        rows, cols, _ = band.notes['ring']
        q = g.grid_faces(rows, cols, closed=True)
        tri = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
        v = b.move(band.v[:rows * cols], g.dense(band.w)[:rows * cols], pose)
        if g.dot(b.vertex_normals(v, tri), v - v.mean(axis=0)).sum() < 0.:
            tri = tri[:, ::-1]
        covers.append(g.Skin(v, tri))
    for name in legs:
        leg = w.named(name)[0]
        table = g.dense(leg.w)
        p = b.move(leg.v, table, pose)
        old = p.copy()
        look = np.flatnonzero(leg.v[:, 2] < high + .03)
        middle = np.array([p[look[np.abs(p[look, 2] - z) < .015]].mean(axis=0) for z in p[look, 2]]) * [1., 1., 0.]
        flat = p[look] * [1., 1., 0.] - middle
        far = np.linalg.norm(flat, axis=1)
        way = flat / np.maximum(far, 1e-6)[:, None]
        for skin in covers:
            hit = skin.ray(p[look] + way * .06, -way, .12)[0]
            over = g.dot(p[look] - hit, way) + gap
            inwards = np.where(over > 0., over * g.step(.030, .020, over), 0.)      # what stands out further belongs to another part
            p[look] -= way * np.minimum(inwards, .8 * far)[:, None]
        leg.v = b.unpose(p, table, pose)
        if leg.near is not None and len(leg.near) == len(leg.v):
            leg.near = leg.near + b.unpose(p, table, pose) - b.unpose(old, table, pose)
        much = np.linalg.norm(p - old, axis=1)
        print(f'TUCK LEGS {name}: {int((much > 5e-4).sum())} points, at most {1000. * much.max():.0f} mm', flush=True)
