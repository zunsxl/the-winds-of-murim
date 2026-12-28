"""A step of 19's own: neighbouring layers that run through each other get their order back, and the weave of the jacket is even."""
import numpy as np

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


OWN = {'under_scarf': under_scarf, 'cut_slivers': cut_slivers, 'shift_gear': shift_gear, 'order': order, 'even_weave': even_weave}
