"""Carry belt props clear of the lap. No extra joints and no bending of hard goods.

Each prop is one rigid object with one set of influences. The mix is chosen
against the dressed body itself in five working poses, so it follows any later
change to the garment weights. Straps blend from the belt into the prop.
"""
from math import cos, radians, sin

import numpy as np
from mathutils.bvhtree import BVHTree

from figure import step


X, Y, Z = np.eye(3)
ARMS = ('clavicle', 'upperarm', 'lowerarm', 'hand', 'index', 'middle', 'ring', 'pinky', 'thumb')


def turn(axis, angle):
    a = radians(angle)
    x, y, z = axis
    k = np.array([[0., -z, y], [z, 0., -x], [-y, x, 0.]])
    return np.eye(3) + sin(a) * k + (1. - cos(a)) * k @ k


def legs(side, thigh, knee, foot=None):
    return {'thigh_' + side: turn(X, -thigh), 'calf_' + side: turn(X, knee),
            'foot_' + side: turn(X, thigh - knee if foot is None else foot)}


POSES = {
    'crouch': {'spine_01': turn(X, 15.), 'spine_03': turn(X, 12.),
               **legs('l', 85., 105.), **legs('r', 85., 105.)},
    'stride': {**legs('l', 32., 8.), **legs('r', -22., 18., 20.)},
    'return': {**legs('r', 32., 8.), **legs('l', -22., 18., 20.)},
    'walk': {**legs('l', 14., 4.), **legs('r', -14., 19., 5.)},
    'twist': {f'spine_0{n}': turn(Z, 11.) for n in range(1, 5)},
}


# Upper and lower arm directions, mirrored for the right side.
SWING = {
    'crouch': {'l': ((.3, -.5, -1.), (.05, -1., -.1)), 'r': ((-.3, -.5, -1.), (-.05, -1., -.1))},
    'stride': {'l': ((.25, .45, -1.), None), 'r': ((-.25, -.45, -1.), None)},
    'reach': {'l': ((.12, -1., 0.), None), 'r': ((-.12, -1., 0.), None)},
}


def between(a, b):
    a, b = a / np.linalg.norm(a), np.array(b) / np.linalg.norm(b)
    axis = np.cross(a, b)
    s = np.linalg.norm(axis)
    return np.eye(3) if s < 1e-9 else turn(axis / s, np.degrees(np.arctan2(s, a @ b)))


def reach(f, key):
    out = {}
    for side, (upper, lower) in SWING.get(key, {}).items():
        sh, el, wr, _ = f.arms[1 if side == 'l' else -1]
        q = between(el - sh, upper)
        out['upperarm_' + side] = q
        target = np.array(lower or upper) / np.linalg.norm(lower or upper)
        out['lowerarm_' + side] = between(wr - el, q.T @ target)
    return out


class Dressed:
    """The bound body, its joints and a signed distance to it in each pose."""

    def __init__(self, f, points, tri, ids, weights):
        self.f = f
        self.h = f.p.height
        self.points, self.tri = points, tri
        self.ids, self.weights = ids, weights
        # Sleeves swing across the belt, so nothing on the hips may follow them.
        arm = np.array([n.startswith(ARMS) for n in f.names])
        self.torso = (arm[ids] * weights).sum(axis=1) <= .25
        self.frames = {'rest': self.pose({})}
        self.frames.update((k, self.pose({**v, **reach(f, k)})) for k, v in POSES.items())
        self.frames['reach'] = self.pose(reach(f, 'reach'))    # only moves the shoulders
        self.trees = {}

    def pose(self, turns):
        out = np.empty((len(self.f.names), 4, 4))
        for j, name in enumerate(self.f.names):
            parent, head, _ = self.f.bones[name]
            m = np.eye(4)
            if name in turns:
                m[:3, :3] = turns[name]
                m[:3, 3] = (head - turns[name] @ head) * self.h
            out[j] = out[self.f.ids[parent]] @ m if parent else m
        return out

    def move(self, key, points, ids, weights):
        m = np.einsum('nk,nkij->nij', weights, self.frames[key][ids][:, :, :3])
        return np.einsum('nij,nj->ni', m[:, :, :3], points) + m[:, :, 3]

    def tree(self, key):
        if key not in self.trees:
            v = self.move(key, self.points, self.ids, self.weights)
            self.trees[key] = BVHTree.FromPolygons(v.tolist(), self.tri.tolist(), all_triangles=True)
        return self.trees[key]

    def field(self, key, low, high, pitch=.018):
        """Sample signed distance on a small grid. Positive is outside the cloth."""
        n = np.ceil((high - low) / pitch).astype(int) + 1
        axes = [low[k] + pitch * np.arange(n[k]) for k in range(3)]
        grid = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1).reshape(-1, 3)
        tree = self.tree(key)
        value, votes = np.empty(len(grid)), np.zeros(len(grid), dtype=int)
        for j, p in enumerate(grid.tolist()):
            hit, normal, _, d = tree.find_nearest(p)
            value[j] = d
            votes[j] = sum((a - b) * c for a, b, c in zip(p, hit, normal)) < 0.
        # The lap can press through the belly in a squat. Its nearest face then
        # looks outward from inside the body, so count crossings on two axes.
        votes = votes.reshape(n)
        for axis in (1, 2):
            votes = votes + self.crossings(tree, axes, axis)
        value = value.reshape(n)
        return low, pitch, np.where(votes >= 2, -value, value)

    def lap(self, key, low, high, pitch=.018):
        """Distance to the trunk and skirts alone. A sleeve is nothing to rest on."""
        n = np.ceil((high - low) / pitch).astype(int) + 1
        grid = np.stack(np.meshgrid(*[low[k] + pitch * np.arange(n[k]) for k in range(3)], indexing='ij'), axis=-1)
        v = self.move(key, self.points, self.ids, self.weights)
        faces = self.tri[self.torso[self.tri].all(axis=1)]
        tree = BVHTree.FromPolygons(v.tolist(), faces.tolist(), all_triangles=True)
        value = [tree.find_nearest(p)[3] for p in grid.reshape(-1, 3).tolist()]
        return low, pitch, np.array(value).reshape(n)

    def crossings(self, tree, axes, axis):
        a, b = [k for k in range(3) if k != axis]
        out = np.zeros([len(q) for q in axes], dtype=int)
        way = np.zeros(3)
        way[axis] = 1.
        start = -2.5 if axis == 1 else -.5
        line = axes[axis]
        for i, u in enumerate(axes[a]):
            for j, v in enumerate(axes[b]):
                p = np.zeros(3)
                p[a], p[b], p[axis] = u + .00031, v + .00017, start
                hits = []
                while len(hits) < 80:
                    hit = tree.ray_cast(p.tolist(), way.tolist())[0]
                    if hit is None:
                        break
                    hits.append(hit[axis])
                    p[axis] = hit[axis] + 1e-5
                inside = np.searchsorted(np.array(hits), line) & 1
                index = [0, 0, 0]
                index[a], index[b], index[axis] = i, j, slice(None)
                out[tuple(index)] = inside
        return out

    def under(self, points, sigma=.024):
        """Average the skin of the torso cloth around each point."""
        spot = np.flatnonzero(self.torso)
        table = np.zeros((len(points), len(self.f.names)))
        for j, p in enumerate(points):
            d = ((self.points[spot] - p) ** 2).sum(axis=1)
            d -= d.min()
            near = d < (3. * sigma) ** 2
            w = np.exp(-.5 * d[near] / sigma ** 2)[:, None] * self.weights[spot[near]]
            np.add.at(table[j], self.ids[spot[near]].ravel(), w.ravel())
        return table / table.sum(axis=1, keepdims=True)


def sample(field, points):
    low, pitch, value = field
    u = np.clip((points - low) / pitch, 0., np.array(value.shape) - 1.001)
    i = u.astype(int)
    t = u - i
    out = 0.
    for corner in range(8):
        b = np.array([corner >> k & 1 for k in range(3)])
        w = np.prod(np.where(b, t, 1. - t), axis=-1)
        k = i + b
        out = out + w * value[k[..., 0], k[..., 1], k[..., 2]]
    return out


def candidates(f, side):
    """Influence mixes for one rigid prop, coarse enough to test exhaustively.

    Equal shares on both lower legs cancel through a step but add up as the
    knees rise together. A small share lifts a prop onto the lap in a squat
    with almost no sway in a walk and no visible change of proportion.
    """
    near = {1: '_l', -1: '_r'}.get(side)
    rows = []
    if near is None:
        for key in ('thigh', 'calf', 'foot'):
            for share in np.arange(.03, .67, .03):
                for base in ('pelvis', 'spine_01'):
                    w = np.zeros(len(f.names))
                    w[f.ids[base]] = 1. - share
                    w[f.ids[key + '_l']] = w[f.ids[key + '_r']] = .5 * share
                    rows.append(w)
    for lift in ('foot', 'calf'):
        for own in ((.5, 1.) if near else (.5,)):
            for share in np.arange(0., .37, .03):
                for thigh in np.arange(0., .61, .05):
                    if (thigh and near is None) or share + thigh > .76:
                        continue
                    full = thigh and share and own < 1.
                    for spine in ((0., 1.) if full else (0., .5, 1.)):
                        w = np.zeros(len(f.names))
                        base = 1. - share - thigh
                        w[f.ids['pelvis']] = base * (1. - spine)
                        w[f.ids['spine_01']] = base * spine
                        if near:
                            w[f.ids['thigh' + near]] = thigh
                        w[f.ids[lift + (near or '_l')]] = own * share
                        w[f.ids[lift + ('_r' if (near or '_l') == '_l' else '_l')]] = (1. - own) * share
                        rows.append(w)
    return np.array(rows)


def loads(f):
    """Mixes of neighbouring vertebrae for a pack. Small angles, so it stays rigid."""
    rows, chain = [], ['spine_02', 'spine_03', 'spine_04', 'spine_05']
    for i in range(4):
        for j in range(i, 4):
            for t in np.arange(0., .51, .1) if j > i else (0.,):
                for a, b in ((i, j), (j, i)):
                    w = np.zeros(len(f.names))
                    w[f.ids[chain[a]]] += 1. - t
                    w[f.ids[chain[b]]] += t
                    rows.append(w)
    return np.array(rows)


def shoulder(body, points, seats, verbose=False):
    """Balance a back load between its shoulder and sash bearings."""
    options = loads(body.f)
    if len(points) > 500:
        points = points[np.linspace(0, len(points) - 1, 500).astype(int)]
    low, high = points.min(axis=0) - .10, points.max(axis=0) + .10
    # Only the side towards the back can touch. Leave out tall poles and brims.
    high[1] = min(high[1], points[:, 1].min() + .22)
    points = points[points[:, 1] < high[1] - .10]
    ones, pads = np.c_[points, np.ones(len(points))], np.c_[seats, np.ones(len(seats))]
    under = body.under(seats, .014)
    rest = sample(body.field('rest', low, high), points)
    total, notes = np.zeros(len(options)), {}
    for key in ('twist', 'crouch', 'stride'):
        frames = body.frames[key]
        field = body.field(key, low, high)
        m = np.einsum('cj,jkl->ckl', options, frames[:, :3])
        d = sample(field, np.einsum('ckl,nl->cnk', m, ones))
        depth = np.maximum(np.minimum(rest, 0.) - d, 0.)
        buried = step(.0005, .006, depth).mean(axis=1)
        skin = np.einsum('nj,jkl,nl->nk', under, frames[:, :3], pads)
        slip = np.linalg.norm(np.einsum('ckl,nl->cnk', m, pads) - skin, axis=2).mean(axis=1)
        total += 24. * buried + 40. * depth.max(axis=1) + 60. * slip
        notes[key] = np.stack((buried, depth.max(axis=1) * 1000., slip * 1000.), axis=1)
    best = int(np.argmin(total))
    if verbose:
        print('LOAD', body.f.p.i, {n: round(float(w), 2) for n, w in zip(body.f.names, options[best]) if w},
              {k: np.round(a[best], 2).tolist() for k, a in notes.items()}, flush=True)
    return options[best]


def ease(body, points, table, tail):
    """Raise each course of a strap out of the crease between lap and belly.

    points holds one row of vertices per course. The lift is a small share of
    the calf on the same side, worth about a centimetre in a deep squat.
    """
    n, m = points.shape[:2]
    flat = points.reshape(-1, 3)
    low, high = flat.min(axis=0) - .05, flat.max(axis=0) + .05
    top = body.f.p.waist * body.h + .16
    high[2] = min(high[2], top + .05)
    use = (points[:, :, 2].max(axis=1) < top) & (points[:, :, 1].mean(axis=1) < body.f.chest[1] * body.h)
    if not use.any():
        return table
    start = sample(body.field('rest', low, high, .012), points)
    rest = np.minimum(start, .003)
    near = np.maximum(start.min(axis=1), 0.)
    keys = ('crouch', 'stride', 'return')
    fields = {key: body.field(key, low, high, .012) for key in keys}
    ones = np.concatenate((points, np.ones((n, m, 1))), axis=2)
    other = '_r' if tail == '_l' else '_l'
    best, choice, total = np.zeros(n), None, np.inf
    # A share of one leg swings the tail through a step. Both together cancel.
    for joints in [(j + tail,) for j in ('calf', 'foot', 'thigh')] + [(j + tail, j + other) for j in ('calf', 'foot')]:
        lift = np.zeros(len(body.f.names))
        for joint in joints:
            lift[body.f.ids[joint]] = 1. / len(joints)
        share_, cost_ = np.zeros(n), np.full(n, np.inf)
        for share in np.arange(0., .199, .009):
            ids, w = pack(table * (1. - share) + lift * share)
            score = np.full(n, .05 * share)
            for key in keys:
                q = np.einsum('nk,nkjl,nml->nmj', w / 1024., body.frames[key][ids][:, :, :3], ones)
                d = sample(fields[key], q)
                depth = np.maximum(rest - d, 0.)
                score += depth.max(axis=1) + 2. * depth.mean(axis=1)
                score += 1.5 * np.maximum(d.min(axis=1) - near - .012, 0.)
            better = use & (score < cost_ - 1e-5)
            share_[better], cost_[better] = share, score[better]
        if cost_[use].sum() < total - 1e-5:
            total, best, choice = cost_[use].sum(), share_, lift
    # Spread the lift so that the band rises in one shallow curve.
    for _ in range(4):
        best[1:-1] = np.maximum(best[1:-1], .5 * (best[:-2] + best[2:]))
    return table * (1. - best[:, None]) + choice * best[:, None]


def clasp(body, points, table, j, tail):
    """One set of influences for a buckle, close to its strap and clear of the coat."""
    f = body.f
    rows = table[max(0, j - 5):j + 6]
    options = [rows]
    # A lapel or a raised arm can push the coat past the strap's own motion.
    for joint in ('calf' + tail, 'clavicle' + tail, 'upperarm' + tail, 'spine_03', 'spine_05'):
        lift = np.zeros(len(f.names))
        lift[f.ids[joint]] = 1.
        limit = .061 if joint.startswith('calf') else .31
        options += [rows * (1. - a) + lift * a for a in np.linspace(limit / 6., limit, 6)]
    options = np.concatenate(options)
    options = np.array([w / 1024. @ np.eye(len(f.names))[k] for k, w in zip(*pack(options))])
    low, high = points.min(axis=0) - .06, points.max(axis=0) + .06
    rest = np.minimum(sample(body.field('rest', low, high, .012), points), .003)
    ones = np.c_[points, np.ones(len(points))]
    total = np.zeros(len(options))
    for key in ('crouch', 'twist', 'reach'):
        frames = body.frames[key][:, :3]
        field = body.field(key, low, high, .012)
        home = np.einsum('j,jkl,nl->nk', table[j], frames, ones).mean(axis=0)
        q = np.einsum('cj,jkl,nl->cnk', options, frames, ones)
        depth = np.maximum(rest - sample(field, q), 0.)
        total += depth.max(axis=1) + 2. * depth.mean(axis=1)
        total += .3 * np.linalg.norm(q.mean(axis=1) - home, axis=1)
    return options[int(np.argmin(total))]


HOVER = 60.    # cost per metre of daylight under a prop in a squat


def settle(body, points, hook, belt, side, verbose=False):
    """Choose the influences of one hard prop. Returns a row over all joints."""
    if len(points) > 240:
        points = points[np.linspace(0, len(points) - 1, 240).astype(int)]
    low, high = points.min(axis=0) - .16, points.max(axis=0) + .16
    ones = np.c_[points, np.ones(len(points))]
    rest = sample(body.field('rest', low, high), points)
    fields = {key: body.field(key, low, high) for key in POSES}
    lap = body.lap('crouch', low, high)

    def weigh(options):
        total, notes = np.zeros(len(options)), {}
        for key in POSES:
            frames = body.frames[key]
            m = np.einsum('cj,jkl->ckl', options, frames[:, :3])
            q = np.einsum('ckl,nl->cnk', m, ones)
            d = sample(fields[key], q)
            depth = np.maximum(np.minimum(rest, .004) - d, 0.)
            buried = step(.0005, .006, depth).mean(axis=1)
            deep = depth.max(axis=1)
            air = sample(lap, q) if key == 'crouch' else d
            float_ = np.maximum(air.min(axis=1) - max(rest.min(), 0.) - .004, 0.)
            anchor = np.einsum('j,jkl->kl', belt, frames[:, :3]) @ np.r_[hook, 1.]
            gap = np.linalg.norm(m @ np.r_[hook, 1.] - anchor, axis=1)
            squash = 1. - np.linalg.svd(m[:, :, :3], compute_uv=False)[:, -1]
            cost = (44. if key == 'crouch' else 24.) * buried + 55. * deep + (HOVER if key == 'crouch' else 14.) * float_
            if key == 'crouch':
                cost += (gap / .09) ** 1.5 + 1.2 * (squash / .22) ** 2
            else:
                cost += .7 * (gap / .04) ** 1.5 + .8 * (squash / .07) ** 2
            total += cost
            notes[key] = np.stack((buried, deep * 1000., float_ * 1000., gap * 1000., squash), axis=1)
        return total, notes

    options = candidates(body.f, side)
    total = weigh(options)[0]
    # One coarse step moves a prop a centimetre or more. Finish with smaller ones
    # from a few unlike mixes, since the best coarse mix may be a dead end.
    starts = []
    for k in np.argsort(total, kind='stable'):
        if all(np.abs(options[k] - w).sum() > .2 for w in starts):
            starts.append(options[k])
        if len(starts) == 8:
            break
    joints = [body.f.ids[n] for n in ('pelvis', 'spine_01', 'thigh_l', 'thigh_r', 'calf_l', 'calf_r', 'foot_l', 'foot_r')]
    found = []
    for row in starts:
        for size in (.02, .02, .01, .01, .005, .005):
            near = [row]
            for a in joints:
                for b in joints:
                    if a != b and row[a] >= size:
                        w = row.copy()
                        w[a] -= size
                        w[b] += size
                        if (w > 1e-6).sum() <= 4:
                            near.append(w)
            row = near[int(np.argmin(weigh(np.array(near))[0]))]
        found.append(row)
    options = np.array(found)
    total, notes = weigh(options)
    best = int(np.argmin(total))
    if verbose:
        print('HANG', body.f.p.i, {n: round(float(w), 2) for n, w in zip(body.f.names, options[best]) if w},
              {k: 'in %.2f deep %.0f float %.0f gap %.0f squash %.2f' % tuple(a[best])
               for k, a in notes.items()}, flush=True)
    return options[best]


# Metal and leather that grips the belt, cords that run from it to the prop,
# and loose cloth. Everything else on the same hook is one rigid object.
FITTINGS = {'Turned belt loop', 'Belt tongue', 'Turned leather', 'Keeper', 'Tongue return',
            'Belt keeper', 'Turned tab', 'Belt staple', 'Peened stud'}
RINGS = {'Hanger', 'Sling ring'}
LINKS = {'Knotted jar sling', 'Sling return', 'Shuttle tie', 'Case suspension', 'Bell braid',
         'Horn sling', 'Bell tether', 'Washed kingfisher webbing', 'Rice straw selvedge',
         'Saber sling', 'Knife frog', 'Bar sling', 'Bundle hitch', 'Slack thong'}
DRAPES = {(13, 'belt_l')}
SEATS = {'Folded saddle tie', 'Sash bearing', 'Bound seat'}


def kind(part, local):
    top = max(v[2] for v in local)
    if part.name in RINGS:
        return 'ring'
    if part.name in FITTINGS and top > -.045:
        return 'belt'
    return 'link' if part.name in LINKS or part.name == 'Ring lashing' else 'prop'


def thong(model, parts):
    """Lash the ring to its tab, and tie on any prop that has no sling of its own."""
    made = []
    if any(p.name in RINGS for p in parts):
        for dx in (-.0036, .0036):
            made.append(model.tube('Ring lashing', 'cord:6E573C',
                                   [(dx, -.0142, -.034), (dx, -.0158, -.049), (dx, -.0142, -.064)], .0016, 4))
    if any(p.name in LINKS for p in parts):
        return made
    solid = [v for p in parts if kind(p, p.verts) == 'prop' for v in p.verts]
    near = [v for v in solid if abs(v[0]) < .024] or solid
    top = max(near, key=lambda v: v[2])
    end = (top[0], top[1], top[2] - .003)    # on the prop itself, never in an open handle
    a = (0., -.0135, -.047)
    for dx in (-.0032, .0032):
        path = [tuple(p + (q - p) * t + (dx if k == 0 else 0.) for k, (p, q) in enumerate(zip(a, end)))
                for t in np.linspace(0., 1., 3)]
        made.append(model.tube('Slack thong', 'cord:6E573C', path, .0017, 4))
    return made


def pack(table):
    """Keep the four strongest joints in exact 1/1024 parts."""
    ids = np.argsort(-table, axis=1, kind='stable')[:, :4]
    values = np.take_along_axis(table, ids, axis=1)
    values = np.where(values < .005, 0., values)
    values /= values.sum(axis=1, keepdims=True)
    out = np.rint(values * 1024.).astype(np.int32)
    out[:, 0] += 1024 - out.sum(axis=1)
    return ids.astype(np.int32), out


def dress(f, obj):
    from survey import positions
    mesh = obj.data
    mesh.calc_loop_triangles()
    tri = np.empty((len(mesh.loop_triangles), 3), dtype='i')
    mesh.loop_triangles.foreach_get('vertices', tri.ravel())
    ids = np.zeros((len(mesh.vertices), 4), dtype=np.int32)
    weights = np.zeros((len(mesh.vertices), 4))
    lookup = [f.ids[g.name] for g in obj.vertex_groups]
    for v in mesh.vertices:
        for j, g in enumerate(v.groups):
            ids[v.index, j], weights[v.index, j] = lookup[g.group], g.weight
    return Dressed(f, positions(mesh).astype('d'), tri, ids, weights)


def bind(fit, f, obj, parts, hooks, verbose=True):
    """Influences for every equipment vertex, keyed by part."""
    body = dress(f, obj)
    result = {}
    for key, (origin, basis) in hooks.items():
        origin, basis = np.array(origin), np.array(basis)
        group = [p for p in parts if p.anchor == key]
        local = {id(p): (np.array(p.verts) - origin) @ basis / fit.scale for p in group}
        sort = {id(p): kind(p, local[id(p)]) for p in group}
        solid = [np.array(p.verts) for p in group if sort[id(p)] == 'prop']
        hook = origin + basis @ np.array([0., -.012, -.045]) * fit.scale
        belt = body.under(hook[None])[0]
        rigid = belt
        if solid:
            cloud = np.concatenate(solid)
            x = cloud[:, 0].mean() - f.bones['pelvis'][1][0] * f.p.height
            rigid = settle(body, cloud, hook, belt, 0 if abs(x) < .03 else 1 if x > 0 else -1, verbose)
            crown = max(q[:, 2].max() for q in (local[id(p)] for p in group if sort[id(p)] == 'prop'))
        # A slack ring tips up as the prop is lifted.
        ring, metal = belt, [np.array(p.verts) for p in group if p.name in RINGS]
        if metal and solid:
            q = np.concatenate(metal)
            clear = [k for k, v in enumerate(q.tolist()) if not under_cloth(body.tree('rest'), v)]
            worst = []
            for t in (.4, .5, .6, .7, .78, .85, .93, 1.):
                ids, w = pack((belt * (1. - t) + rigid * t)[None])
                m = np.einsum('j,jkl->kl', w[0] / 1024., body.frames['crouch'][ids[0], :3])
                sunk = [under_cloth(body.tree('crouch'), v) for v in (q[clear] @ m[:, :3].T + m[:, 3]).tolist()]
                worst.append((round(float(np.mean(sunk)), 2) + .05 * t, t))
            t = min(worst)[1]
            ring = belt * (1. - t) + rigid * t
        for p in group:
            q, n = local[id(p)], len(p.verts)
            if sort[id(p)] == 'belt':
                table = np.repeat(belt[None], n, axis=0)
            elif sort[id(p)] == 'ring':
                table = np.repeat(ring[None], n, axis=0)
            elif p.name == 'Ring lashing':
                t = np.clip((q[:, 2].max() - q[:, 2]) / np.ptp(q[:, 2]), 0., 1.)[:, None]
                table = belt * (1. - t) + ring * t
            elif sort[id(p)] == 'link':
                high = q[:, 2].max() - .004
                low = min(high - .022, max(crown - .004, q[:, 2].min()))
                t = np.clip((high - q[:, 2]) / (high - low), 0., 1.)[:, None]
                if p.name == 'Slack thong':    # three rows, the last one tied to the prop
                    t = (np.arange(n) * 3 // n * .5)[:, None]
                table = ring * (1. - t) + rigid * t
            elif (f.p.i, key) in DRAPES:
                # A towel folds over the lap but still hangs from its ring.
                table = .25 * body.under(np.array(p.verts), .034) + .75 * rigid
            else:
                table = np.repeat(rigid[None], n, axis=0)
            result[id(p)] = pack(table)
    # A back load, its padded seats and the straps between them.
    back = [p for p in parts if p.anchor == 'back']
    load = None
    if back:
        seats = [np.mean(p.verts, axis=0) for p in back if p.name == 'Sash bearing']
        if not seats:
            seats = [np.mean(np.concatenate([p.verts for p in back]), axis=0)]
        shell = np.concatenate([np.array(p.verts) for p in back if p.name not in SEATS])
        # Where the straps leave the shoulder the load hangs from the blades.
        blade = np.array([f.chest[0], 0., f.p.shoulder - .035]) * f.p.height
        blade[1] = shell[:, 1].min()
        seats += [blade] * max(1, len(seats))
        load = shoulder(body, shell, np.array(seats), verbose)
    for p in back:
        v = np.array(p.verts)
        table = np.repeat(load[None], len(v), axis=0)
        if p.name in SEATS:
            table[:] = body.under(v.mean(axis=0)[None] - [[0., .008, 0.]], .014)[0]
            if p.name == 'Folded saddle tie':
                y = v[:, 1]
                t = np.clip((y - y.min()) / max(np.ptp(y), .001) * 1.3 - .15, 0., 1.)[:, None]
                table = table * (1. - t) + load * t
        result[id(p)] = pack(table)
    straps = [p for p in parts if p.anchor == 'harness']
    courses, current = [], None
    for p in straps:
        v = np.array(p.verts)
        if p.name == 'Shoulder webbing':
            rows = v.reshape(-1, 8, 3).mean(axis=1)
            table = body.under(rows, .015)
            span = np.r_[0., np.cumsum(np.linalg.norm(np.diff(rows, axis=0), axis=1))]
            # The last handspan hangs free between the shoulder blade and load.
            t = step(span[-1] - .11, span[-1] - .012, span)[:, None]
            table = table * (1. - t) + load * t
            for _ in range(3):
                table[1:-1] = .25 * (table[:-2] + table[2:]) + .5 * table[1:-1]
            table = ease(body, v.reshape(-1, 8, 3), table,
                               '_l' if rows[0, 0] > f.bones['pelvis'][1][0] * f.p.height else '_r')
            current = rows, table
        rows, table = current
        if p.name == 'Shoulder webbing':
            pick = np.repeat(np.arange(len(rows)), 8)
        elif p.name == 'Bound edge':
            pick = np.repeat(np.arange(len(rows)), len(v) // len(rows))
        else:
            # The buckle does not bend. Its bar and tongue share the frame's row.
            if p.name == 'Bent bronze keeper':
                near = int(np.argmin(np.linalg.norm(rows - v.mean(axis=0), axis=1)))
                held = clasp(body, v, table, near,
                             '_l' if rows[0, 0] > f.bones['pelvis'][1][0] * f.p.height else '_r')
            table, pick = held[None], np.zeros(len(v), dtype=int)
        result[id(p)] = pack(table[pick])
    for p in parts:
        if p.anchor == 'cape':
            result[id(p)] = fit.reeds[id(p)]
    return result


def skin(f, body):
    """Return a lookup of the interpolated body weights at a surface point."""
    from mathutils.geometry import barycentric_transform
    from mathutils import Vector
    axes = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    joint = [f.ids[g.name] for g in body.vertex_groups]
    mesh = body.data

    def at(tree, p):
        co, _, face, _ = tree.find_nearest(p)
        corners = [mesh.vertices[k] for k in mesh.polygons[face].vertices]
        row = np.zeros(len(f.names))
        for amount, v in zip(barycentric_transform(co, *(v.co for v in corners), *axes), corners):
            for g in v.groups:
                row[joint[g.group]] += max(0., amount) * g.weight
        return row / row.sum()
    return at


def neck(f, row):
    """Share of the neck and head in a set of weights."""
    return sum(row[f.ids[n]] for n in f.names if n.startswith('neck_') or n == 'head')


def under_cloth(tree, p):
    """Majority of three ray parities. The cape folds over itself at the armpit."""
    votes = 0
    for way in ((.31, .87, .38), (-.72, .21, .66), (.13, -.41, -.9)):
        size = sum(c * c for c in way) ** .5
        way = [c / size for c in way]
        q, crossed = list(p), 0
        while crossed < 60:
            hit = tree.ray_cast(q, way)[0]
            if hit is None:
                break
            crossed += 1
            q = [c + 1e-5 * d for c, d in zip(hit, way)]
        votes += crossed & 1
    return votes >= 2


def cling(body, tree, at, points, enough=np.inf):
    """Bind a reed to the cape beneath it.

    Following the surface row by row is best on open cloth. Where the cape
    folds, a reed held at one of its rows stays on top. Take whichever sinks
    least with the arms down, in a squat, turning and reaching forward.
    Returns the influences and the depth left, in millimetres over all rows.
    """
    v = np.array(points)
    mid = .5 * (v[0::4] + v[2::4])
    rows = np.array([at(tree, p) for p in mid.tolist()])
    n = len(rows)
    options = [rows, .5 * (rows + rows.mean(axis=0))] + [np.repeat(r[None], n, axis=0) for r in rows]
    options += [.5 * (rows + r) for r in rows[::3]]
    rest = np.array([under_cloth(body.tree('rest'), p) for p in v.tolist()])
    best, least = None, enough
    for k, option in enumerate(options):
        ids, weights = pack(np.repeat(option, 4, axis=0))
        cost = .02 * k
        for key in ('crouch', 'stride', 'reach', 'twist'):
            q = body.move(key, v, ids, weights / 1024.)
            deep = [body.tree(key).find_nearest(p)[3] * 1000. + 1. for p, r in zip(q.tolist(), rest)
                    if not r and under_cloth(body.tree(key), p)]
            cost += sum(min(d, 12.) for d in deep) / 4.
            if cost >= least:
                break
        if cost < least:
            best, least = (ids, weights), cost
        if least < .5:
            break
    return best, least


def fringe(g):
    """Lay the rain cape's loose straw cards on the cape instead of through the neck.

    The groom's own fringe followed a frontal projection inward past the
    shoulder. Here a card may leave the cape but never sink behind it.
    """
    import random
    import bpy
    import groom
    # Draw the replaced set first, so the later braids keep their random state.
    start = len(g.verts)
    g.rain_fringe()
    faces = sum(min(face) >= start for face in g.faces)
    for items in (g.verts, g.uv, g.tint, g.skin):
        del items[start:]
    del g.faces[len(g.faces) - faces:]
    state = g.rng.getstate()
    g.rng = rng = random.Random(4127)
    at = skin(g.f, bpy.data.objects[g.f.p.stem + '_Body'])
    for s in (-1, 1):
        for k in range(20):
            d = (k + rng.uniform(.2, .8)) / 20.
            x0 = 130. + s * (20. + 52. * d)
            y0 = 212. + rng.uniform(-5., 5.)
            # Roots belong on the cape or collar, never on the throat or chin.
            for y0 in np.arange(y0, y0 + 66., 6.):
                hit = g.project((x0, y0))
                if hit[1] is not None and neck(g.f, at(g.tree, hit)) < .12:
                    break
            fall, drift = rng.uniform(40., 78.), s * rng.uniform(4., 20.)
            path = groom.sample([(x0, y0), (x0 + .25 * drift, y0 + .3 * fall),
                                 (x0 + .66 * drift, y0 + .68 * fall), (x0 + drift, y0 + fall)], 9)
            half = .5 * rng.uniform(6., 10.)
            rows = []
            for j, (u, v) in enumerate(path):
                t = j / 8.
                row = [g.project((u + side * half * (1. - .41 * t * t), v)) for side in (-1, 0, 1)]
                for rail, p in enumerate(row):
                    last = rows[-1][rail][1] if rows else None
                    if p[1] is None:
                        p[1] = last if last is not None else row[1][1]
                    if p[1] is None:
                        break
                    if last is not None:    # hang free over a hollow, step out over a ridge
                        p[1] = min(p[1], last + .0035)
                if any(p[1] is None for p in row):
                    break
                front = min(p[1] for p in row)
                for p in row:
                    p[1] = min(p[1], front + .003) - (0. if not rows else .0012 + .004 * t * t)
                rows.append(row)
            if len(rows) < 9 or np.abs(np.diff([r[1][1] for r in rows])).max() > .03:
                continue
            if neck(g.f, at(g.tree, rows[0][1])) > .12:
                continue
            g.ribbon(rows, rng.choice(['B4884D', '926436', 'CFAF6F', 'B78A49', 'D8B478']), 3, 'spine_05')
    g.rng = random.Random()
    g.rng.setstate(state)
