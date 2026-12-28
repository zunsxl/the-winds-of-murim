"""A step of 19's own: neighbouring layers that run through each other get their order back, and the weave of the jacket is even."""
import numpy as np

from costume_press import order, place as _place, triangles as _triangles
import garment as g


def even_weave(w, name, least=.5, most=2., rings=6, rounds=60, near=None):
    """Relax the weave where the cut has drawn it out: the UVs of a small region find their true size again. No point moves.

    A triangle whose weave runs below `least` or above `most` times the median of its piece starts a region, `rings` of neighbours
    take a share. Only the outer cloth counts, not turned hems. near: [x, y, z, reach] in the bind pose, only there. The rim of the region keeps its UVs, so no seam opens.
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
    count = int(bad.sum())
    for _ in range(rings if count else 0):
        touch = np.zeros(len(p), bool)
        touch[corner[bad]] = True
        bad |= touch[corner].any(axis=1) & outer
    region = np.flatnonzero(bad & (real > 1e-9))
    if not count:
        return print(f'EVEN WEAVE {name}: nothing to do', flush=True)
    rim = np.zeros(len(p), bool)
    rim[corner[~bad]] = True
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
    now, wide2, fine2, _ = scale(p)
    uv[owner[:, None], slot] = p[corner]
    flipped = int((now[region] * side < 0.).sum()) - int((drawn[region] * side < 0.).sum())
    off = lambda x, y: float(((y[region] < least * true) | (x[region] > most * true)) @ real[region]) * 5e3      # cm2
    if flipped > 0 or off(wide2, fine2) > off(wide, fine):
        return print(f'EVEN WEAVE {name}: no better, left as it is ({flipped} turned, {off(wide, fine):.2f} to {off(wide2, fine2):.2f} cm2)', flush=True)
    piece.uv = uv
    print(f'EVEN WEAVE {name}: {count} triangles off, {len(region)} relaxed. Off scale {off(wide, fine):.2f} cm2 before, {off(wide2, fine2):.2f} now, '
          f'finest {fine[region].min() / true:.2f} to {fine2[region].min() / true:.2f}', flush=True)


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


def under_scarf(w, name, scarf, along=(), deep=.007, reach=.028, behind=.03, pose='stance'):
    """Draw the neck edge of a fitted garment in under a scarf where it stands out through the scarf's lower edge.

    along: what is sewn on it there. deep: metres behind the scarf's outside. reach: what stands
    out further is the shoulder beside the scarf and stays. behind: only this far behind the middle of the scarf.
    """
    b, cover = w.body, w.named(scarf)[0]
    q = b.move(cover.v, g.dense(cover.w), pose)
    skin, middle = g.Skin(q, _triangles(cover)), .5 * (q.min(axis=0) + q.max(axis=0))
    for piece in [w.named(name)[0], *(p for p in w.pieces if p.name in along)]:
        table = g.dense(piece.w)
        p = b.move(piece.v, table, pose)
        flat = (p - middle) * [1., 1., 0.]
        far = np.linalg.norm(flat, axis=1)
        out = flat / np.maximum(far, 1e-6)[:, None]
        look = np.flatnonzero((p[:, 2] > q[:, 2].min()) & (flat[:, 1] > behind) & (far < .20))
        hit = skin.ray(p[look] + out[look] * .12, -out[look], .30)[0]
        there = g.dot(p[look] - hit, out[look]) + deep           # how far it stands out through the scarf, no hit gives nan
        much = np.zeros(len(p))
        much[look] = np.where(there > 0., there * g.step(reach, .7 * reach, there), 0.)
        v = np.where((much > 0.)[:, None], b.unpose(p - out * much[:, None], table, pose), piece.v)
        print(f'UNDER SCARF {piece.name}: {int((much > 1e-4).sum())} points, by at most {1000. * much.max():.0f} mm', flush=True)
        _place(piece, v)


def hang_tools(w, group, facing, tilt):
    """Pivot the tool roll on its sling ring. The roll, pockets and tools hang as one, clear of the folded belt."""
    import core
    import strip

    def pick(*labels):
        return strip.pick(w.ctx, [f'{group}/{label}' for label in labels])

    b, gear = w.body, w.ctx.gear
    v = core.vertices(gear)
    weights = g.weights_of(gear, b.names)
    p = b.move(v, weights, 'stance')
    roll = p[pick('Leather tool roll')]
    ring = p[pick('Sling ring')]
    pockets = p[pick('Tool pocket')]
    if not len(roll) or not len(ring) or not len(pockets):
        raise ValueError(f'Expected a tool roll, ring and pockets on {group}')
    pivot = ring.mean(axis=0)
    # Longest and thinnest directions of the hide, with the pocket side facing out.
    up, _, out = np.linalg.svd(roll - roll.mean(axis=0), full_matrices=False)[2]
    up *= np.sign(up[2])
    out *= np.sign(out @ (pockets.mean(axis=0) - roll.mean(axis=0)))
    old = np.stack((np.cross(up, out), up, out))

    # Measure the hang on the wearer stooped over his work. A vertical roll in
    # the bind pose would swing out in front when he bends.
    a, t = np.radians([facing, tilt])
    front, vertical = np.array([np.sin(a), -np.cos(a), 0.]), np.array([0., 0., 1.])
    new = np.stack((np.cross(vertical, front), np.cos(t) * vertical - np.sin(t) * front,
                    np.cos(t) * front + np.sin(t) * vertical))
    swing = pick('*') & ~pick('Belt keeper', 'Turned tab', 'Peened stud', 'Ring lashing', 'Sling ring')
    goal = pivot + (p[swing] - pivot) @ old.T @ new
    v[swing] = b.unpose(goal, weights[swing], 'stance')
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()


def shift_gear(w, group, by):
    """Move old equipment by a few millimetres, where two pieces of it stand in each other. by: metres [x, y, z] in the bind pose."""
    import core
    import strip
    gear = w.ctx.gear
    pick = strip.pick(w.ctx, [group])
    v = core.vertices(gear)
    v[pick] += np.asarray(by, 'd')
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'SHIFT {group}: {int(pick.sum())} points by {1000. * np.linalg.norm(by):.0f} mm', flush=True)


OWN = {'under_scarf': under_scarf, 'cut_slivers': cut_slivers, 'shift_gear': shift_gear, 'hang_tools': hang_tools,
       'order': order, 'even_weave': even_weave}
