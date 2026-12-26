"""Relax high-strain seams in skin space. No corrective shapes or extra joints."""
import numpy as np


def under_load(arm, figure, pose):
    """Sample the idle bone deformations in a height-normalized rest frame."""
    from mathutils import Matrix
    pose(arm, figure, 0.)
    transforms = {}
    for name in figure.names:
        joint = arm.pose.bones[name]
        m = np.array(joint.matrix @ joint.bone.matrix_local.inverted())
        m[:3, 3] /= figure.p.height
        transforms[name] = m
    for joint in arm.pose.bones:
        joint.matrix_basis = Matrix.Identity(4)
    return transforms


def relax(points, edges, start, end, initial, active, passes):
    """Solve bounded scalar blend coordinates on the triangle edge graph.

    Moving a weight by one translates its vertex by end-start. Project the
    excess extension of each edge onto those two endpoint derivatives. A small
    positional anchor keeps a relaxed panel from drifting along a sleeve.
    """
    chosen = np.flatnonzero(active[edges].any(axis=1))
    if not len(chosen):
        return initial
    region, local = np.unique(edges[chosen].ravel(), return_inverse=True)
    a, b = local.reshape(-1, 2).T
    x = points[region]
    extent = np.linalg.norm(x[a] - x[b], axis=1)
    fixed = start[region]
    direction = end[region] - fixed
    t = initial[region].copy()
    target = t.copy()
    mobile = active[region]
    grad = direction * mobile[:, None]
    inv = 1. / np.maximum(1., np.bincount(local.ravel()))
    da, db = grad[a], grad[b]
    def dot(u, w):
        return np.einsum('ij,ij->i', u, w)
    for _ in range(passes):
        v = fixed + t[:, None] * direction
        edge = v[a] - v[b]
        distance = np.sqrt(dot(edge, edge) + 1e-16)
        normal = edge / distance[:, None]
        lo, hi = .62 * extent, 1.073 * extent + .00035
        extra = distance - np.clip(distance, lo, hi)
        ga, gb = dot(da, normal), -dot(db, normal)
        delta = -extra / (ga * ga + gb * gb + .000037)
        update = np.bincount(a, weights=ga * delta, minlength=len(region))
        update += np.bincount(b, weights=gb * delta, minlength=len(region))
        t = np.clip(t + 1.19 * update * inv + (.00051 if passes > 65 else .0014) * (target - t), 0., 1.)
    output = initial.copy()
    output[region] = t
    return output


def sleeve(frames, v, edges, tail, side, full, arm, elbow, hand, cap, h):
    def at(key):
        f = frames[key]
        return v @ f[:3, :3].T + f[:3, 3]

    chest, upper, lower = at('spine_05'), at('upperarm' + tail), at('lowerarm' + tail)
    upper = upper + cap[:, None] * (chest - upper)
    z = v[:, 2]
    if full:
        region = ((side > .012) & (side < .246) & (z > .292) & (z < h + .02) &
                  (hand < .012) & (arm > .12))
        a = chest + arm[:, None] * (upper - chest)
        b = chest + arm[:, None] * (lower - chest)
        elbow = relax(v, edges, a, b, elbow, region, 243)
    region = ((side > -.051) & (side < .106) & (z > h - .174) &
              (z < h + .066) & (hand < .01) & (arm > .002))
    blend = upper + elbow[:, None] * (lower - upper)
    arm = relax(v, edges, chest, blend, arm, region, 32)
    return arm, elbow


def limit(figure, table, count):
    """Keep the strongest joints of each vertex without a jump between neighbours.

    Cutting a list at a fixed length drops a whole joint wherever two of them
    trade places at the cut. Fade each survivor by its lead over the first
    joint left out, so a joint has already reached zero when it changes rank.
    """
    table = np.maximum(table, 0.)
    n = np.arange(table.shape[1])
    for final in (False, True):
        # The first joint left out sets the threshold for every survivor.
        cut = np.partition(table, -count - 1, axis=0)[-count - 1]
        if final:
            break
        # Return a crowded-out twist to its parent, which preserves the total
        # influence of the limb.
        for key, (parent, _, _) in figure.bones.items():
            if '_twist_' in key:
                row = table[figure.ids[key]]
                fold = np.minimum(row, cut * cut / np.maximum(row, 1e-9))
                table[figure.ids[parent]] += fold
                row -= fold
    ids = np.argpartition(table, -count, axis=0)[-count:]
    vals = table[ids, n]
    vals = vals * (1. - (cut / np.maximum(vals, 1e-9)) ** 2)
    # Five equal joints would cancel altogether. Never seen on this cast.
    vals = np.where(vals.sum(axis=0) > 1e-4, vals, table[ids, n])
    return ids.T.copy(), (vals / vals.sum(axis=0)).T


def axis_turn(axis, degrees):
    """Rotation matrix about a rest-space axis."""
    x, y, z = np.asarray(axis, dtype='d') / np.linalg.norm(axis)
    k = np.array([[0., -z, y], [z, 0., -x], [-y, x, 0.]])
    a = np.radians(degrees)
    return np.eye(3) + np.sin(a) * k + (1. - np.cos(a)) * k @ k


def between(a, b):
    a, b = (np.asarray(t, dtype='d') / np.linalg.norm(t) for t in (a, b))
    axis = np.cross(a, b)
    size = np.linalg.norm(axis)
    return axis_turn(axis, np.degrees(np.arctan2(size, a @ b))) if size > 1e-9 else np.eye(3)


def chain(figure, turns):
    """Deformation matrix of every joint for a set of rest-space rotations."""
    out = {}
    for name, (parent, head, _) in figure.bones.items():
        m = out[parent].copy() if parent else np.eye(4)
        if name in turns:
            local = np.eye(4)
            local[:3, :3] = turns[name]
            local[:3, 3] = head - turns[name] @ head
            m = m @ local
        out[name] = m
    return out


def aim(figure, upper, lower=None):
    """Point both arms along mirrored directions, given for the left side."""
    turns = {}
    for side, tail in ((1, '_l'), (-1, '_r')):
        shoulder, elbow, wrist, _ = figure.arms[side]
        mirror = np.array([side, 1., 1.])
        q = between(elbow - shoulder, upper * mirror)
        turns['upperarm' + tail] = q
        target = (upper if lower is None else lower) * mirror
        turns['lowerarm' + tail] = between(wrist - elbow, q.T @ target)
    return turns


def workouts(figure):
    """Everyday extremes that a finished skin has to survive, in fitted units."""
    x, y, z = np.eye(3)
    poses = []
    for lead, trail in (('_l', '_r'), ('_r', '_l')):
        poses.append({'thigh' + lead: axis_turn(x, -30.), 'calf' + lead: axis_turn(x, 9.),
                      'thigh' + trail: axis_turn(x, 21.5), 'calf' + trail: axis_turn(x, 19.)})
        poses.append({'thigh' + lead: axis_turn(x, -17.), 'calf' + lead: axis_turn(x, 5.),
                      'thigh' + trail: axis_turn(x, 16.), 'calf' + trail: axis_turn(x, 21.)})
    squat = {'spine_01': axis_turn(x, 14.), 'spine_03': axis_turn(x, 12.)}
    for tail in ('_l', '_r'):
        squat['thigh' + tail] = axis_turn(x, -80.)
        squat['calf' + tail] = axis_turn(x, 98.)
    poses.append(squat)
    raised = aim(figure, np.array([.27, -.13, 1.]))
    for tail, side in (('_l', 1.), ('_r', -1.)):
        raised['clavicle' + tail] = axis_turn(y, -side * 19.)
    poses += [raised, aim(figure, np.array([1., 0., .04])), aim(figure, np.array([.16, -1., -.05])),
              aim(figure, np.array([.34, .03, -1.]), np.array([.12, -.92, .4]))]
    for turn in (-1., 1.):
        bend = {f'spine_0{i}': axis_turn(z, 10.5 * turn) for i in range(1, 5)}
        bend.update({k: axis_turn(z, a * turn) for k, a in
                     (('neck_01', 14.), ('neck_02', 14.), ('head', 22.))})
        poses.append(bend)
    poses.append({'neck_01': axis_turn(x, 11.), 'head': axis_turn(x, 23.)})
    return [chain(figure, turns) for turns in poses]


def settle(figure, points, edges, frames, ids, weights, face=None, passes=60,
           slack=1.12, cover=None, hold=1.):
    """Share out residual strain over all working poses at once.

    Each edge has a permitted range of lengths. Project the excess in every
    pose onto the blend weights of its two ends. Hands and the face keep the
    weights they were given, and no vertex gains a joint it does not have.
    A first solve with little slack shapes the cloth. A second one with more
    slack and no anchor only levels out what is still close to tearing.
    `cover` holds the layers found by `layers`. While the legs swing, the outer
    one has to stay in front of the inner one, as far as `hold` insists.
    """
    poses = [frames] + workouts(figure)
    names = figure.names
    fixed = np.zeros(len(points), dtype=bool)
    digits = np.array([k.startswith(('hand_', 'index', 'middle', 'ring', 'pinky', 'thumb'))
                       for k in names])
    fixed |= (digits[ids] * weights).sum(axis=1) > .5
    if face is not None:
        fixed[face] = True
    rest = np.linalg.norm(points[edges[:, 0]] - points[edges[:, 1]], axis=1)
    lift = np.concatenate((points, np.ones((len(points), 1))), axis=1)
    shapes = []
    strained = np.zeros(len(edges), dtype=bool)
    for pose in poses:
        m = np.stack([pose[k] for k in names])[:, :3]
        # Bring each joint's copy of the vertex next to its own rest position
        # to keep single precision throughout the solve.
        shape = np.einsum('nkij,nj->nki', m[ids], lift).astype('f')
        shapes.append(shape)
        x = np.einsum('nk,nkj->nj', weights, shape)
        size = np.linalg.norm(x[edges[:, 0]] - x[edges[:, 1]], axis=1)
        strained |= size > rest * max(1.2, slack) + .0004
        if slack < 1.5:
            strained |= size < rest * .55 - .0004
    near = np.zeros(len(points), dtype=bool)
    near[edges[strained]] = True
    if cover:
        near[cover[0]] = True
    for _ in range(12):
        near[edges[near[edges].any(axis=1)]] = True
    near &= ~fixed
    pick = near[edges].any(axis=1)
    outer, inner, gap, away = cover or (np.empty(0, 'i'), np.empty(0, 'i'),
                                        np.empty(0), np.empty((0, 3)))
    use = near[outer]
    ends = np.concatenate((edges[pick].ravel(), outer[use], inner[use]))
    region, local = np.unique(ends, return_inverse=True)
    a, b = local[:2 * pick.sum()].reshape(-1, 2).T
    outer, inner = local[2 * pick.sum():].reshape(2, -1)
    gap, away = gap[use].astype('f'), away[use]
    # Follow the inner normals through the four poses with swinging legs.
    swing = [np.einsum('nkij,nj->nki', np.stack([pose[k] for k in names])[:, :3, :3][ids[region[inner]]],
                       away).astype('f') for pose in poses[1:5]] if len(outer) else []
    rest = rest[pick].astype('f')
    count, k = len(region), ids.shape[1]
    free = near[region][:, None].astype('f')
    shapes = [s[region] for s in shapes]
    origin = weights[region].astype('f')
    load = origin.copy()
    member = (origin > 0.).astype('f') * free
    slots = np.arange(k)
    ka, kb = (a[:, None] * k + slots).ravel(), (b[:, None] * k + slots).ravel()
    lo, hi = (.62 if slack < 1.5 else .3) * rest, slack * rest + .0003
    anchor = .004 if slack < 1.5 else 0.
    # Pairs of slots at either end of an edge that hold the same joint.
    tag = ids[region]
    pairs = [np.flatnonzero((tag[a, p] == tag[b, q]) & (origin[a, p] > 0.)
                            & (origin[b, q] > 0.)) for p in range(k) for q in range(k)]
    near_a = np.concatenate([a[row] * k + n // k for n, row in enumerate(pairs)])
    near_b = np.concatenate([b[row] * k + n % k for n, row in enumerate(pairs)])
    # A joint missing from a neighbour has to fade out on the way there, or the
    # solve would bring back the jump that the pruning avoids. It may fade no
    # faster than what doubles an edge, given how far the joint pulls away.
    lever = np.max([np.linalg.norm(s - np.einsum('nk,nkj->nj', origin, s)[:, None], axis=2)
                    for s in shapes], axis=0).ravel()
    ramp = 2.2 * rest
    lever = np.maximum(lever, 1e-3)
    room = np.full(count * k, 9., dtype='f')
    for end, other in ((a, b), (b, a)):
        has = (tag[end][:, :, None] == tag[other][:, None]) & (origin[other] > 0.)[:, None]
        lost, slot = np.nonzero(~has.any(axis=2) & (free[other] > 0.))
        np.minimum.at(room, end[lost] * k + slot, ramp[lost] / lever[end[lost] * k + slot])
    span = np.concatenate([ramp[row] for row in pairs]) * 2. / (lever[near_a] + lever[near_b])
    for _ in range(24):
        np.minimum.at(room, near_a, room[near_b] + span)
        np.minimum.at(room, near_b, room[near_a] + span)
    room = np.where(free > 0., room.reshape(count, k), 9.)
    ties = np.maximum(np.bincount(np.r_[a, b], minlength=count), 1).astype('f')[:, None]
    rested = np.zeros(len(shapes), dtype=int)
    for turn in range(passes):
        total = np.zeros_like(load)
        votes = np.ones(count, dtype='f')
        for n, shape in enumerate(shapes):
            # Look in on a solved pose only now and then.
            if turn < rested[n]:
                continue
            x = np.einsum('nk,nkj->nj', load, shape)
            edge = x[a] - x[b]
            size = np.sqrt(np.einsum('ij,ij->i', edge, edge) + 1e-14)
            error = size - np.clip(size, lo, hi)
            busy = np.flatnonzero(error)
            if 0 < n <= len(swing):
                out = np.einsum('nk,nkj->nj', load[inner], swing[n - 1])
                out /= np.maximum(np.linalg.norm(out, axis=1), 1e-6)[:, None]
                deep = np.einsum('ij,ij->i', x[outer] - x[inner], out) - gap
                low = np.flatnonzero(deep < 0.)
                o, out = outer[low], out[low]
                grad = np.einsum('nkj,nj->nk', shape[o] - x[o][:, None], out)
                push = (load[o] + .02) * member[o] * grad
                push *= (-hold * deep[low] / ((push * grad).sum(axis=1) + 1e-5))[:, None]
                # The search gives each outer vertex one partner.
                total[o] += push
                votes[o] += hold
            if not len(busy):
                rested[n] = turn + 6
                continue
            i, j = a[busy], b[busy]
            normal = edge[busy] / size[busy, None]
            ga = np.einsum('nkj,nj->nk', shape[i] - x[i][:, None], normal)
            gb = -np.einsum('nkj,nj->nk', shape[j] - x[j][:, None], normal)
            da, db = (load[i] + .02) * member[i] * ga, (load[j] + .02) * member[j] * gb
            denom = (da * ga).sum(axis=1) + (db * gb).sum(axis=1) + 1e-5
            alpha = (-error[busy] / denom)[:, None]
            both = np.r_[ka.reshape(-1, k)[busy].ravel(), kb.reshape(-1, k)[busy].ravel()]
            total += np.bincount(both, np.r_[(alpha * da).ravel(), (alpha * db).ravel()],
                                 minlength=count * k).reshape(count, k)
            votes += np.bincount(np.r_[i, j], minlength=count)
        # Average the corrections. Opposite strides would otherwise overshoot.
        move = np.clip(1.4 * total / votes[:, None], -.05, .05)
        load = np.maximum(load + move + anchor * (origin - load) * free, 0.)
        # Keep the correction even. Alternate edges would otherwise pull their
        # vertices back and forth and leave the cloth faceted.
        if turn % 2:
            flat = load.ravel()
            mean = np.bincount(near_a, flat[near_b], minlength=count * k)
            mean += np.bincount(near_b, flat[near_a], minlength=count * k)
            load += .02 * free * (mean.reshape(count, k) / ties - load)
        for _ in range(2):
            load = np.minimum(load, room)
            load /= np.maximum(load.sum(axis=1, keepdims=True), 1e-6)
    result = weights.copy()
    result[region] = load
    return result


def layers(points, triangles, active, reach=.075, cell=.007, side=1.):
    """Pair each vertex with the surface it lies on, straight below its normal.

    A positive side finds the next layer, such as a trouser leg under a coat.
    A negative one finds the back of the same cloth. Returns the outer and the
    inner vertices, the clearance to keep and the direction it is measured in.
    """
    a, b, c = points[triangles].transpose(1, 0, 2)
    n = np.repeat(np.cross(b - a, c - a), 3, axis=0)
    normal = np.stack([np.bincount(triangles.ravel(), n[:, k], len(points)) for k in range(3)], axis=1)
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-20)[:, None]
    pool = np.flatnonzero(active)
    low = points[pool].min(axis=0) - 2 * cell
    def key(q):
        i, j, k = np.floor((q - low) / cell).astype('int64').T
        return (i * 4096 + j) * 4096 + k
    order = np.argsort(key(points[pool]), kind='stable')
    found = pool[order]
    keys = key(points[found])
    least, clear = (.003, .002) if side > 0 else (.0005, -.001)
    best = np.full(len(points), 9.)
    under = np.full(len(points), -1)
    corners = np.stack(np.meshgrid(*[(-.5, .5)] * 3), axis=-1).reshape(-1, 3) * cell
    for depth in np.arange(cell * .8, reach, cell * .8):
        for corner in corners:
            k = key(points[pool] - depth * normal[pool] + corner)
            first = np.searchsorted(keys, k)
            number = np.searchsorted(keys, k, 'right') - first
            start = np.repeat(first - np.cumsum(number) + number, number)
            o, i = np.repeat(pool, number), found[start + np.arange(number.sum())]
            d = points[o] - points[i]
            up = np.einsum('ij,ij->i', d, normal[o])
            off = np.linalg.norm(d - up[:, None] * normal[o], axis=1)
            good = (up > least) & (off < cell) \
                & (side * np.einsum('ij,ij->i', d, normal[i]) > clear) \
                & (side * np.einsum('ij,ij->i', normal[o], normal[i]) > .3)
            o, i, score = o[good], i[good], (up + off)[good]
            rank = np.argsort(-score, kind='stable')
            o, i, score = o[rank], i[rank], score[rank]
            closer = score < best[o]
            best[o[closer]], under[o[closer]] = score[closer], i[closer]
    outer = np.flatnonzero(under >= 0)
    inner = under[outer]
    away = side * normal[inner]
    gap = np.einsum('ij,ij->i', points[outer] - points[inner], away)
    return outer, inner, np.minimum(gap, .003), away


def neighbours(triangles, count):
    """Pairs of triangles on either side of every edge."""
    edges = np.sort(np.concatenate((triangles[:, :2], triangles[:, 1:], triangles[:, ::2])), axis=1)
    owner = np.tile(np.arange(len(triangles)), 3)
    keys = edges[:, 0].astype('int64') * count + edges[:, 1]
    order = np.argsort(keys, kind='stable')
    keys, owner = keys[order], owner[order]
    same = np.flatnonzero(keys[1:] == keys[:-1])
    return owner[same], owner[same + 1]


def unfold(points, triangles, edges, fixed, reach, angle=142., passes=90):
    """Open the hairline ridges that a collapse leaves folded flat on itself.

    Pry the two flanks of each folded pair apart and round its corners a
    little. No vertex moves further than `reach`. A pinched ridge is a couple
    of millimetres tall, so the cloth around it, its outline and its texture
    stay where they are.
    """
    n = len(points)
    first, second = neighbours(triangles, n)
    # The corner of each triangle that is not on the shared edge.
    def apex(own, other):
        inside = (triangles[own][:, :, None] == triangles[other][:, None]).any(axis=2)
        return triangles[own, np.argmin(inside, axis=1)]
    tip, tail = apex(first, second), apex(second, first)
    a, b = edges.T
    count = np.maximum(np.bincount(edges.ravel(), minlength=n), 1)
    limit, flat = np.cos(np.radians((angle, 150.)))
    start = np.asarray(points, dtype='d')
    v = start.copy()
    best, fewest = v, None
    for turn in range(passes + 1):
        corner = v[triangles]
        normal = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-20)[:, None]
        bend = np.einsum('ij,ij->i', normal[first], normal[second])
        folds = np.count_nonzero(bend < flat)
        if fewest is None or folds < fewest:
            best, fewest = v.copy(), folds
        k = np.flatnonzero(bend < limit)
        if turn == passes or not len(k):
            break
        i, j, c, d = first[k], second[k], tip[k], tail[k]
        # A ridge opens outwards and a crease opens inwards.
        way = np.where(np.einsum('ij,ij->i', v[d] - v[c], normal[i]) < 0., 1., -1.)[:, None]
        push = np.zeros_like(v)
        votes = np.zeros(n)
        for at, turned in ((c, normal[i]), (d, normal[j])):
            np.add.at(push, at, way * turned * reach * .05)
            np.add.at(votes, at, 1.)
        pick = np.zeros(n, dtype=bool)
        pick[triangles[np.r_[i, j]]] = True
        pick &= ~fixed
        mean = np.stack([np.bincount(a, row[b], n) + np.bincount(b, row[a], n)
                         for row in v.T], axis=1) / count[:, None]
        move = .03 * (mean - v) + push / np.maximum(votes, 1.)[:, None]
        shift = (v + move - start)[pick]
        size = np.linalg.norm(shift, axis=1)
        v[pick] = start[pick] + shift * np.minimum(1., reach / np.maximum(size, 1e-12))[:, None]
    return best
