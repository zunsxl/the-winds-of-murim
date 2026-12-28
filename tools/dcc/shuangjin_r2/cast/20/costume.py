"""A step of 20's own: neighbouring layers that run through each other get their order back."""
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


def calm_sculpt(w, at, reach, passes=300, arms=.25, neck=.3):
    """Even out relief that the old sculpt carries on the trunk, such as cords that hold nothing. at: its middle in the bind pose, reach: metres.
    Points that move with the arms by more than `arms` stay, so the armhole keeps its edge, and those
    of the collar, that move with the neck by more than `neck`.
    """
    b = w.body
    e = g.edges_of(b.tri[~b.gone])
    k = (g.step(reach, .6 * reach, np.linalg.norm(b.v - np.asarray(at), axis=1)) * g.step(arms, .3 * arms, b.arm) * ~b.head * g.step(neck, .8 * neck, b.neck))[:, None]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(b.v)), 1)[:, None]
    v, n = b.v.copy(), b.vertex_normals(b.v, b.tri[~b.gone])
    level = lambda p: np.stack([np.bincount(e[:, 0], p[e[:, 1], q], len(p)) + np.bincount(e[:, 1], p[e[:, 0], q], len(p)) for q in range(3)], axis=1) / count
    for _ in range(25):
        n = g.unit(n + level(n))
    for _ in range(passes):                                     # only in and out: an edge between two cloths keeps its line
        v += .5 * k * n * g.dot(level(v) - v, n)[:, None]
    far = np.linalg.norm(v - b.v, axis=1)
    b.reshape(v)
    print(f'CALM SCULPT: {(far > .0005).sum()} points, at most {1000. * far.max():.1f} mm', flush=True)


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


def fresh_normals(w, places):
    """Work the shading normals of the body out anew where its relief was evened out. The stored ones still follow the old relief.
    places: [x, y, z, reach] in the bind pose. After every step that moves the body."""
    b, mesh = w.body, w.ctx.body.data
    _, vertex, normal = core.corners(mesh)
    tri = b.tri[~b.gone]
    a, c, d = b.v[tri].transpose(1, 0, 2)
    _, same = np.unique(b.v.round(6), axis=0, return_inverse=True)
    same = same.ravel()
    total = np.zeros((same.max() + 1, 3))
    face = np.cross(c - a, d - a)
    for k in range(3):
        np.add.at(total, same[tri[:, k]], face)
    fresh = g.unit(total)[same]
    k = np.max([g.step(q[3], .75 * q[3], np.linalg.norm(b.v - np.asarray(q[:3]), axis=1)) for q in places], axis=0) * ~b.head
    k = np.where(np.linalg.norm(total[same], axis=1) > 1e-12, k, 0.)[vertex][:, None]
    mesh.normals_split_custom_set(g.unit(g.lerp(normal, fresh[vertex], k)).tolist())
    mesh.update()
    turned = np.degrees(np.arccos(np.clip(g.dot(normal, fresh[vertex]), -1., 1.)))[k[:, 0] > .5]
    print(f'FRESH NORMALS: {len(turned)} corners, they were off by {np.median(turned):.1f} degrees at the median, {np.quantile(turned, .95):.1f} at p95', flush=True)


OWN = {'tuck_legs': tuck_legs, 'fresh_normals': fresh_normals, 'calm_hem': core.hook(16, 'costume').calm_hem, 'calm_sculpt': calm_sculpt, 'smooth_rim': smooth_rim, 'order': order}
