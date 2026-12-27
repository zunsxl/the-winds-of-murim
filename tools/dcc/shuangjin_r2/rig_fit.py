"""Cloth weights found by measurement: try the working poses, see what stretches or falls through, correct it.

The weights start from what Costume bound. Corrections are smooth fields: every garment piece has its own nested
grids of nodes, from palm-wide to finger-wide, and only the nodes move. So a fault is spread over the cloth around
it, and no single point can jump. Each round is judged with the four influences that will be delivered.

Works on numbers alone. Metres, bind pose.
"""
import numpy as np

import rig_skin as skins

SIZES = (.30, .14, .065, .03)       # node distances of the nested grids
EASY, LIMIT = 1.12, 1.5             # stretch that costs a little, stretch that costs a lot. The standard fails 2.
SHORT, SQUASH = .75, .3             # cloth shorter than this share of its length creases, and what that costs
CLEAR, NEAR, REACH = .4, .02, .15    # price of falling through, layers this close count in full or half, how far to look
EVEN = 6e-4                         # price of a joint that takes over within one metre, times metres squared
DEEP = .03                          # metres of falling through that cost as much as a doubled edge
LEVER = .12                         # square of a typical distance, in metres, between two joints' idea of a point


class Field:
    """Smooth corrections over the points of some pieces, as values at grid nodes."""

    def __init__(self, v, piece, size):
        cell = v / size + .37
        low = np.floor(cell).astype(int)
        part = cell - low
        keys, share = [], []
        for corner in np.ndindex(2, 2, 2):
            at = low + corner
            keys.append(((piece * 512 + at[:, 0] + 128) * 512 + at[:, 1] + 128) * 512 + at[:, 2] + 128)
            share.append(np.prod(np.where(corner, part, 1. - part), axis=1))
        used, node = np.unique(np.stack(keys, axis=1), return_inverse=True)
        self.count, self.node, self.share = len(used), node.reshape(-1, 8), np.stack(share, axis=1).astype('f')

    def at(self, values):
        """Values of all nodes, read at every point."""
        out = np.zeros((len(self.node), values.shape[1]), 'f')
        for k in range(8):
            out += self.share[:, k, None] * values[self.node[:, k]]
        return out

    def gather(self, values):
        """Sum of the values of all points at each node."""
        wide = values.shape[1]
        out = [np.bincount(self.node.ravel(), (self.share * values[:, k, None]).ravel(), self.count) for k in range(wide)]
        return np.stack(out, axis=1).astype('f')

    def pick(self, values, ids):
        """The same as `at`, for four joints per point only."""
        flat, wide, out = values.ravel(), values.shape[1], np.zeros(ids.shape, 'f')
        for k in range(8):
            out += self.share[:, k, None] * flat[self.node[:, k, None] * wide + ids]
        return out

    def drop(self, rows, ids, values, wide):
        """The way back: slopes of four joints per point, summed at the nodes."""
        code = self.node[rows][:, :, None] * wide + ids[rows][:, None]
        pull = self.share[rows][:, :, None] * values[:, None]
        return np.bincount(code.ravel(), pull.ravel(), self.count * wide).reshape(-1, wide).astype('f')


class Trial:
    """Everything the poses have to answer to: edges, layers tied together and layers over each other."""

    def __init__(self, v, tri, ties, over, poses, hold, even):
        self.vh = np.c_[v, np.ones(len(v))].astype('f')
        self.scale = np.array([q[1] for q in poses], 'f')
        # A pose may name a third number: how much more it costs there when a lower layer comes through.
        self.cover = self.scale * np.array([q[2] if len(q) > 2 else 1. for q in poses], 'f')
        self.m = np.stack([q[0][:, :3] for q in poses], axis=1).astype('f')              # joint, pose, 3, 4
        self.flat = self.m.reshape(len(self.m), -1)
        edge = skins.edges(tri)
        edge = edge[(hold[edge] > 0.).any(axis=1)]
        area = np.zeros(len(v))
        for k in range(3):
            np.add.at(area, tri[:, k], skins.normals(v, tri)[1] / 3.)
        self.area = area = area / max(area.sum(), 1e-9)
        degree = np.maximum(np.bincount(edge.ravel(), minlength=len(v)), 1)
        self.a, self.b = np.concatenate((edge, ties)).T
        rest = np.linalg.norm(v[self.a] - v[self.b], axis=1)
        tied = np.arange(len(self.a)) >= len(edge)
        self.rest, self.true = np.maximum(rest, .004).astype('f'), np.where(tied, 0., rest).astype('f')
        self.easy = np.where(tied, rest + .004, np.maximum(EASY * rest, rest + .001)).astype('f')
        self.hard = np.where(tied, rest + .008, np.maximum(LIMIT * rest, rest + .002)).astype('f')
        self.much = (area[self.a] / degree[self.a] + area[self.b] / degree[self.b]).astype('f')
        self.much[tied] = .5 * (area[self.a] + area[self.b])[tied]
        # Hanging cloth also pays for a sudden change of its joints, which would show as a crease.
        self.fold = np.flatnonzero((even[edge] > 0.).all(axis=1))
        self.crease = (EVEN * self.much[self.fold] * even[edge[self.fold]].min(axis=1)
                       / np.maximum(rest[self.fold], .004) ** 2).astype('f')
        self.under, self.face, self.bary, self.side, self.gap = over
        self.weight = (CLEAR * np.maximum(area[self.under], .25 * area.mean()) * NEAR / (NEAR + self.gap)).astype('f')
        self.bary, self.gap = self.bary.astype('f'), np.minimum(.6 * self.gap, .004).astype('f')
        self.busy = None

    def pose(self, w):
        q = (w @ self.flat).reshape(len(w), -1, 3, 4)
        return np.einsum('npij,nj->npi', q, self.vh)

    def cost(self, w, soft=.02, every=False):
        """Cost of some weights and its slope for every point and joint, as (rows, values)."""
        x = self.pose(w)
        slope = np.zeros_like(x)
        # Most edges are at ease in every pose. Look at the rest closely, and at all of them now and then.
        some = self.busy if self.busy is not None and not every else np.arange(len(self.a))
        d = x[self.a[some]] - x[self.b[some]]
        now = np.sqrt((d * d).sum(axis=2))
        if every or self.busy is None:
            keep = ((now > .93 * self.easy[some, None]) | (now < 1.07 * SHORT * self.true[some, None])).any(axis=1)
            some, d, now = some[keep], d[keep], now[keep]
            self.busy = some
        rest = self.rest[some, None]
        light = np.maximum(now - self.easy[some, None], 0.) / rest
        heavy = np.maximum(now - self.hard[some, None], 0.) / rest
        much = self.much[some, None] * self.scale
        squash = np.maximum(SHORT * self.true[some, None] - now, 0.) / rest
        # Past twice the limit the cost grows evenly, or a few bad edges would steer everything.
        most = np.minimum(heavy, 1.)
        cost = float((much * (soft * light ** 2 + most * (2. * heavy - most) + SQUASH * squash ** 2)).sum())
        g = (2. * much * (soft * light + most - SQUASH * squash) / rest / np.maximum(now, 1e-6))[:, :, None] * d
        live = (g != 0.).any(axis=(1, 2))
        # How firmly each point is held: by its edges, and by the layers next to it.
        firm = (2. * much * np.where(heavy > 0., 1., soft * (light > 0.) + SQUASH * (squash > 0.))).sum(axis=1)[live]
        self.tight, self.pressed = np.zeros(len(w), 'f'), np.zeros(len(w), 'f')
        for i, sign in ((self.a[some][live], 1.), (self.b[some][live], -1.)):
            add(slope, i, sign * g[live])
            self.tight += np.bincount(i, firm, len(w)).astype('f')
        if len(self.under):
            corner = x[self.face]                                                     # pair, corner, pose, 3
            n = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
            n *= self.side[:, None, None] / np.maximum(np.sqrt((n * n).sum(axis=2)), 1e-12)[:, :, None]
            base = np.einsum('nk,nkpi->npi', self.bary, corner)
            deep = np.maximum(self.gap[:, None] - ((base - x[self.under]) * n).sum(axis=2), 0.) / DEEP
            deep = np.minimum(deep, 1.5)
            much = self.weight[:, None] * self.cover
            cost += float((much * deep ** 2).sum())
            g = (-2. * much * deep / DEEP)[:, :, None] * n
            live = (g != 0.).any(axis=(1, 2))
            firm = (2. * much * (deep > 0.) / DEEP ** 2).sum(axis=1)[live]
            add(slope, self.under[live], -g[live])
            self.pressed += np.bincount(self.under[live], firm, len(w)).astype('f')
            for k in range(3):
                add(slope, self.face[live, k], self.bary[live, k, None, None] * g[live])
                self.pressed += np.bincount(self.face[live, k], self.bary[live, k] * firm, len(w)).astype('f')
        turned = (slope[:, :, :, None] * self.vh[:, None, None, :]).reshape(len(w), -1) @ self.flat.T
        if len(self.fold):
            a, b = self.a[self.fold], self.b[self.fold]
            d = w[a] - w[b]
            cost += float((self.crease * (d * d).sum(axis=1)).sum())
            g = 2. * self.crease[:, None] * d
            add(turned, a, g)
            add(turned, b, -g)
            self.tight += np.bincount(np.r_[a, b], np.tile(2. * self.crease * self.rest[self.fold] ** 2 / LEVER, 2), len(w)).astype('f')
        rows = np.flatnonzero((turned != 0.).any(axis=1))
        return cost, rows, turned[rows]


def layers(v, tri, piece, rows):
    """What lies next to each point, outwards and inwards: (points, triangles, places in them, sides, gaps)."""
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(v.tolist(), tri.tolist(), all_triangles=True)
    n, face = skins.vertex_normals(v, tri), skins.normals(v, tri)[0]
    found = []
    for i in rows.tolist():
        for way in (n[i], -n[i]):
            at, left = v[i] + .0006 * way, REACH
            for _ in range(5):
                hit, _, f, d = tree.ray_cast(at.tolist(), way.tolist(), left)
                if hit is None:
                    break
                if piece[tri[f, 0]] != piece[i]:
                    # Both must look the same way, or this is the far side of a sleeve or of the other leg.
                    if face[f] @ n[i] > .3:
                        found.append((i, f, *hit))
                    break
                at, left = np.array(hit) + .0008 * way, left - d - .0008
    found = np.array(found, 'd').reshape(-1, 5)
    under, f = found[:, 0].astype(int), found[:, 1].astype(int)
    a, b, c = v[tri[f]].transpose(1, 0, 2)
    g = np.cross(b - a, c - a)
    k = np.maximum(np.einsum('ij,ij->i', g, g), 1e-26)
    s = np.einsum('ij,ij->i', np.cross(found[:, 2:] - a, c - a), g) / k
    t = np.einsum('ij,ij->i', np.cross(b - a, found[:, 2:] - a), g) / k
    gap = np.einsum('ij,ij->i', found[:, 2:] - v[under], g / np.sqrt(k)[:, None])
    return under, tri[f], np.stack((1. - s - t, s, t), axis=1), np.sign(gap), abs(gap)


def add(into, index, values):
    """np.add.at for blocks of values, but quick."""
    order = np.argsort(index, kind='stable')
    index = index[order]
    first = np.flatnonzero(np.r_[True, index[1:] != index[:-1]]) if len(index) else np.zeros(0, int)
    if len(first):
        into[index[first]] += np.add.reduceat(values[order], first, axis=0)


def strongest(full, count=4):
    """The strongest joints of each point, faded so that none drops out abruptly: (joints, weights)."""
    k = min(count + 1, full.shape[1])
    top = np.argpartition(-full, k - 1, axis=1)[:, :k]
    val = np.take_along_axis(full, top, axis=1)
    order = np.argsort(-val, axis=1)
    top, val = np.take_along_axis(top, order, axis=1), np.maximum(np.take_along_axis(val, order, axis=1), 0.)
    if k > count:
        val = val[:, :count] * (1. - (val[:, count:] / np.maximum(val[:, :count], 1e-9)) ** 2)
    top = top[:, :count]
    return top, val / np.maximum(val.sum(axis=1, keepdims=True), 1e-9)


def table(ids, w, wide):
    out = np.zeros((len(ids), wide), 'f')
    np.put_along_axis(out, ids, w, axis=1)
    return out


def widen(v, piece, full, area, free, size=.3, much=.15):
    """Let every joint reach a little further over its piece of cloth, so that a fit has something to work with."""
    field = Field(v, piece, size)
    total = field.gather(area[:, None])
    mean = field.at(field.gather(area[:, None] * full) / np.maximum(total, 1e-12))
    mean /= np.maximum(mean.sum(axis=1, keepdims=True), 1e-9)
    return full + much * free[:, None] * (mean - full)


def fit(v, tri, full, poses, hold, piece, ties, over, loose, even, rounds=((24, 6), (30, 4)), calm=.002, say=None):
    """Better weights for the points with hold above 0.

    `poses` holds (matrices of the joints of `full`, weight), `loose` how far each point may take on new joints,
    `even` which points belong to hanging cloth that must not crease.
    A correction multiplies weights. So a joint that fades out at some line keeps fading out there.
    """
    trial = Trial(v, tri, ties, over, poses, hold, even)
    fields = [Field(v, piece, size) for size in SIZES]
    full, hold, area = full.astype('f'), hold.astype('f')[:, None], trial.area.astype('f')
    best = trial.cost(full, every=True)[0], full
    if say:
        say('start', round(1e4 * best[0], 3))
    wide, step = full.shape[1], 1.
    for part, (count, most) in enumerate(rounds):
        # First more joints than a point may keep, then the strongest of them.
        reach = widen(v, piece, best[1], area, (loose * hold[:, 0]).astype('f')) if part == 0 else best[1]
        ids, start = strongest(reach, most)
        best = np.inf, best[1]
        now = [np.zeros((f.count, wide), 'f') for f in fields]
        step = min(step, 1.)
        ahead, good, low, speed, held = [c.copy() for c in now], now, np.inf, 0, [0.] * len(fields)
        for turn in range(count + 1):
            w = start * np.exp(np.clip(sum(f.pick(c, ids) for f, c in zip(fields, ahead)) * hold, -4., 4.))
            w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-9)
            whole = table(ids, w, wide)
            cost, rows, g = trial.cost(whole, every=turn % 5 == 0)
            if cost < best[0]:
                best = cost, whole
            if say and turn % 6 == 0:
                say(turn, round(1e4 * cost, 3), len(trial.busy), len(rows), round(step, 3))
            if turn == count:
                break
            if cost > 1.03 * low:                   # overshot: go back and take shorter steps
                ahead, now = [c.copy() for c in good], [c.copy() for c in good]
                step, speed, low = .5 * step, 0, 1.03 * low
                continue
            if cost < low:
                good, low = [c.copy() for c in ahead], cost
            step *= 1.05
            # Only the difference between joints counts, because the weights of a point add up to one.
            g = np.take_along_axis(g + calm * area[rows, None] * (whole[rows] - full[rows]), ids[rows], axis=1)
            g = (g - (g * w[rows]).sum(axis=1, keepdims=True)) * hold[rows] * w[rows] / (w[rows] + .1)
            speed += 1
            keep = min((speed - 1.) / (speed + 2.), .9)
            for k, (size, f) in enumerate(zip(SIZES, fields)):
                # Stretch feels only the change across a node, so wide nodes may move further. Pressure feels it all.
                firm = LEVER * f.gather((trial.tight / size ** 2 + trial.pressed)[:, None])
                held[k] = np.maximum(.8 * held[k], firm + .02 * firm.mean())
                move = np.clip(step * f.drop(rows, ids, g, wide) / held[k], -.25, .25)
                new = ahead[k] - move
                ahead[k], now[k] = new + keep * (new - now[k]), new
    return best[1]
