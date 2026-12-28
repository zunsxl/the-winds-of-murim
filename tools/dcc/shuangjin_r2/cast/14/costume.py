"""Steps of 14's own: clean edges where the old sculpted shirt and sleeve meet the new linen."""
import numpy as np

import core
import costume_shell as shell
import garment as g


def trim_inside(w, name, under, reach=.014, only=None):
    """Cut what of a shell stands out beyond the inner border of the collar sewn on it, as small teeth.

    There the shell's own open edge lies farther from the collar than the cloth itself. Beyond the outer border it is the
    other way round, and nothing is touched. reach: how far from the edge a tooth may begin, metres. only: [x, y, z, radius],
    the one place where it works.
    """
    made, piece = w.shells[name], w.named(name)[0]
    edge = made['v'][np.unique(np.concatenate(made['loops']))]
    co, n, _, _ = shell._cover(w, under)['skin'].nearest(piece.v)
    aside = piece.v - co - n * g.dot(piece.v - co, n)[:, None]
    far = np.linalg.norm(aside, axis=1)
    out = np.zeros(len(piece.v), bool)
    here = np.linalg.norm(piece.v - only[:3], axis=1) < only[3] if only else True
    for k in np.flatnonzero(here & (far > .0004) & (np.linalg.norm(piece.v - co, axis=1) < reach)):
        way = edge - piece.v[k]
        size = np.linalg.norm(way, axis=1)
        j = size.argmin()
        out[k] = size[j] < reach and way[j] @ aside[k] >= -.2 * size[j] * far[k]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    gone = out[ids].any(axis=1)
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'TRIM INSIDE {name}: {gone.sum()} faces beyond {under} cut', flush=True)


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


def lift_over(w, names, low, reach=.028, gap=.0015, pose='stance'):
    """Raise a band over what is left of the sculpted neck cloth. That belongs to the neck, so it may not move itself.

    low: only above this height, metres. reach: how far out the old cloth may stand. The band comes up softly around it.
    """
    b = w.body
    keep = ~b.gone
    skin = g.Skin(b.move(b.v, b.w, pose), b.tri[keep])
    for piece in w.named(names):
        rows, cols, ring = piece.notes['grid']
        size = rows * cols
        table = g.dense(piece.w)
        x = b.move(piece.v, table, pose)
        face, back = x[:size], x[size:2 * size]
        n = g.unit(face - back)
        hit, normal = skin.ray(back - n * .001, n, reach)
        high = np.where(np.isfinite(hit[:, 0]), np.linalg.norm(hit - face, axis=1) + gap, 0.) * (piece.v[:size, 2] > low)
        need = high.reshape(rows, cols)
        up = need.copy()
        for _ in range(3):                                     # its neighbours come along
            wide = np.pad(up, 1, 'edge')
            up = np.max([wide[1 + i:rows + 1 + i, 1 + j:cols + 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
        for _ in range(6):
            wide = np.pad(up, 1, 'edge')
            up = np.maximum(need, (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:] + 2. * up) / 6.)
        up *= np.clip((np.arange(rows) - 2.) / 3., 0., 1.)[:, None]      # its first end lies hidden under the coat and stays there
        move = (n * up.reshape(-1, 1))[np.r_[np.arange(size), np.arange(size), ring]]
        piece.v = b.unpose(x + move, table, pose)
        print(f'LIFT OVER {piece.name}: {(need > 0.).sum()} points, at most {1000. * up.max():.1f} mm', flush=True)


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


def cut_cloth(w, on, places, radius, pose='stance'):
    """Take away old sculpted cloth that comes through a band in a pose. The skin below the band and the cloth above its upper edge stay.

    places: [x, y, z] in the bind pose. radius: metres round each of them.
    """
    b = w.body
    piece = w.named(on)[0]
    rows, cols, _ = piece.notes['grid']
    size = rows * cols
    x, body = b.move(piece.v, g.dense(piece.w), pose), b.move(b.v, b.w, pose)
    back = x[size:2 * size]
    out = g.unit(x[:size] - back)
    here = np.flatnonzero(np.min([np.linalg.norm(b.v[b.tri].mean(axis=1) - np.asarray(q), axis=1) for q in places], axis=0) < radius)
    corner = body[b.tri[here]].reshape(-1, 3)
    near = np.array([np.linalg.norm(back - q, axis=1).argmin() for q in corner], int)
    way = corner - back[near]
    high = g.dot(way, out[near])
    beside = np.linalg.norm(way - out[near] * high[:, None], axis=1)
    through = ((high > .0002) & (beside < .0075)).reshape(-1, 3).any(axis=1)
    b.gone[here[through]] = True
    print(f'CUT CLOTH over {on}: {int(through.sum())} of {len(here)} triangles there', flush=True)


def keep_here(w, places, radius):
    """Leave the body where one looks in beside an open collar. The build takes away what lies deep under a garment, and there the
    cut would be seen. places: [x, y, z] in the bind pose. radius: metres round each of them.
    """
    b, usual = w.body, w.body.conceal
    middle = b.v[b.tri].mean(axis=1)
    mine = np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius

    def conceal(*a, **k):
        there = ~b.gone & mine
        usual(*a, **k)
        back = there & b.gone
        b.gone[back] = False
        print(f'KEEP HERE: {int(back.sum())} triangles stay', flush=True)

    b.conceal = conceal


def set_back(w, side, low, high, much, sharp=(-.15, .6)):
    """Set the front of a trouser leg back, where an apron hides it. Seen from the side and from behind the leg keeps its shape.

    low, high: heights between which this grows to `much` metres. sharp: from where to where round the leg, 1 is straight ahead.
    """
    piece = w.named('Trouser leg_' + side)[0]
    rows, cols, _ = piece.notes['ring']
    middle = piece.near[:rows * cols].reshape(rows, cols, 3).mean(axis=1)
    middle = middle[np.argsort(middle[:, 2])]

    def back(p):
        out = p[:, :2] - np.stack([np.interp(p[:, 2], middle[:, 2], middle[:, k]) for k in (0, 1)], axis=1)
        ahead = -out[:, 1] / np.maximum(np.linalg.norm(out, axis=1), 1e-6)              # -Y is the front
        return np.c_[np.zeros(len(p)), much * g.step(low, high, p[:, 2]) * g.step(*sharp, ahead), np.zeros(len(p))]

    move = back(piece.near)
    piece.v, piece.near = piece.v + move, piece.near + move
    print(f'SET BACK {piece.name}: by {1000. * np.linalg.norm(move, axis=1).max():.0f} mm in front', flush=True)


def sink(w, places, radius, deep):
    """Let the body lie a little deeper beside an open collar. The old sculpted clothing touches the lining there, and what comes
    through a garment is taken away later, which would leave a hole. places: [x, y, z] in the bind pose. deep: metres, fades out to `radius`.
    """
    b = w.body
    far = np.min([np.linalg.norm(b.v - np.asarray(q), axis=1) for q in places], axis=0)
    k = deep * g.step(radius, .6 * radius, far)
    b.reshape(b.v - b.n * k[:, None])
    print(f'SINK: {int((k > 0.).sum())} points by at most {1000. * k.max():.1f} mm', flush=True)


def own_sides(w, name, above, turn=60.):
    """Give the outer side, the rim and the inner side of a shell their own points along its upper edge. No point moves.

    Where both sides share a point, their normals cancel out, and in an exported file such a point is lit from the wrong side.
    above: height in metres. turn: faces that meet at a larger angle than this do not share a point any more.
    """
    piece = w.named(name)[0]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    n = np.cross(piece.v[ids[:, 2]] - piece.v[ids[:, 0]], piece.v[ids[:, 3]] - piece.v[ids[:, 1]])
    flat = np.flatnonzero(piece.faces[:, 3] < 0)
    n[flat] = np.cross(piece.v[ids[flat, 1]] - piece.v[ids[flat, 0]], piece.v[ids[flat, 2]] - piece.v[ids[flat, 0]])
    size = np.linalg.norm(n, axis=1)
    n = n / np.maximum(size, 1e-15)[:, None]
    faces, of = piece.faces.copy(), list(range(len(piece.v)))
    at = {}
    for f in np.flatnonzero((piece.v[ids][..., 2] > above).any(axis=1)).tolist():
        for c in range(4):
            if faces[f, c] >= 0 and piece.v[faces[f, c], 2] > above:
                at.setdefault(int(faces[f, c]), []).append((f, c))
    for point, corners in at.items():
        groups = []
        for f, c in sorted(corners, key=lambda q: -size[q[0]]):              # the largest face of a side gives its direction
            mine = next((q for q in groups if n[q[0][0]] @ n[f] > np.cos(np.radians(turn))), None)
            if mine is None:
                groups.append([(f, c)])
            else:
                mine.append((f, c))
        for group in groups[1:]:
            of.append(point)
            for f, c in group:
                faces[f, c] = len(of) - 1
    piece.faces, piece.v, piece.dye, piece.w = faces, piece.v[of], piece.dye[of], g.dense(piece.w)[of]
    if piece.near is not None:
        piece.near = piece.near[of]
    print(f'OWN SIDES {name}: {len(of) - len(set(of))} points twice above {above:.3f}', flush=True)


def even_band(w, name, passes=30, pose='stance', keep=.06, most=.004):
    """Take the steps out of a long sewn band: both borders become slow curves in the pose in which it is seen.

    passes: rounds of evening along its length. keep: metres at both ends that stay as they are.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size, table = rows * cols, g.dense(piece.w)
    x = b.move(piece.v, table, pose)
    face, back = x[:size].reshape(rows, cols, 3), x[size:2 * size].reshape(rows, cols, 3)
    along = 0 if rows > cols else 1
    m = np.moveaxis((face + back) / 2., along, 0)
    run = g.lengths(m[:, m.shape[1] // 2])
    k = (g.step(0., keep, run) * g.step(0., keep, run[-1] - run))[:, None, None]
    q = m.copy()
    for _ in range(passes):
        for size_ in (.5, -.53):                                # in and out again, so that the band does not shrink round the neck
            q[1:-1] += size_ * k[1:-1] * (.5 * (q[:-2] + q[2:]) - q[1:-1])
    far = np.linalg.norm(q - m, axis=2, keepdims=True)
    q = m + (q - m) * np.minimum(1., most / np.maximum(far, 1e-9))
    shift = np.moveaxis(q - m, 0, along).reshape(size, 3)
    _place(piece, b.unpose(x + shift[np.r_[np.arange(size), np.arange(size), ring]], table, pose))
    print(f'EVEN BAND {name}: at most {1000. * np.linalg.norm(shift, axis=1).max():.1f} mm', flush=True)


def clean_collar(w, name, under, reach=.030, low=1.25, hidden=.020):
    """Take away every bit of a shell that shows on the neck's side of the collar sewn on it, wherever the cut has left it.

    A point belongs to the neck's side when the nearest place of the collar lies on that collar's inner border. low: only above
    this height, metres. hidden: so far under that border the shell goes too, or it would come out when the collar bends.
    """
    piece, cover = w.named(name)[0], w.named(under)[0]
    rows, cols, ring = cover.notes['grid']
    face = cover.v[:rows * cols].reshape(rows, cols, 3)
    sides = [face[:, 0], face[:, -1]] if rows > cols else [face[0], face[-1]]
    axis = np.array([w.neck_axis(z) for z in (low, w.body.joint('head')[2])]).mean(axis=0)
    far = [np.linalg.norm((q - axis)[q[:, 2] > low][:, :2], axis=1).mean() for q in sides]
    inner, outer = sides[int(np.argmin(far))], sides[int(np.argmax(far))]
    look = np.flatnonzero(piece.v[:, 2] > low)
    p = piece.v[look]
    d_in, d_out = (np.min(np.linalg.norm(p[:, None] - g.lerp(q[:-1], q[1:], t)[None], axis=2), axis=1) if t is not None else None for q, t in ((inner, .5), (outer, .5)))
    co, n, _, _ = shell._cover(w, under)['skin'].nearest(p)
    beside = np.linalg.norm(p - co - n * g.dot(p - co, n)[:, None], axis=1)
    out = np.zeros(len(piece.v), bool)
    out[look] = (d_in < np.where(beside > .0004, reach, hidden)) & (d_in < d_out) & (np.linalg.norm(p - co, axis=1) < .035)
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    gone = out[ids].any(axis=1)
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'CLEAN COLLAR {name}: {gone.sum()} faces on the inner side of {under} cut', flush=True)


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


def soft_weights(w, name, reach=.03, pose='stance', near=None, hold=True):
    """Let neighbours in a shell share their joints more evenly, over `reach` metres, without moving it in the pose.
    near: [x, y, z, metres] in the bind pose, only there, fading out from half of that distance.
    hold=False: the bind pose stays instead, and the pose gives way. For a raised arm, or the cloth crumples at rest, where wear is painted.

    A raised arm and the fit of the weights otherwise dent a sleeve in patches.
    """
    b, piece = w.body, w.named(name)[0]
    table, v = g.dense(piece.w).astype('d'), np.asarray(piece.v, 'd')
    x, out = b.move(v, table, pose), np.empty_like(table)
    order = np.argsort(v[:, 0], kind='stable')
    s = v[order]
    for part in np.array_split(np.arange(len(v)), len(v) // 300 + 1):
        a, c = np.searchsorted(s[:, 0], (s[part, 0].min() - 2.2 * reach, s[part, 0].max() + 2.2 * reach))
        far = np.linalg.norm(s[part, None] - s[None, a:c], axis=2)
        k = np.where(far < 2.2 * reach, np.exp(-(far / reach) ** 2), 0.)
        out[order[part]] = (k / k.sum(axis=1, keepdims=True)) @ table[order[a:c]]
    if near is not None:
        k = g.step(near[3], .5 * near[3], np.linalg.norm(v - near[:3], axis=1))[:, None]
        out = k * out + (1. - k) * table
    four = np.argsort(-out, axis=1)[:, :4]
    keep = np.zeros_like(out)
    np.put_along_axis(keep, four, np.take_along_axis(out, four, axis=1), axis=1)
    piece.w = (keep / keep.sum(axis=1, keepdims=True)).astype('f')
    if hold:
        _place(piece, b.unpose(x, piece.w, pose))
    if name in getattr(w, 'shells', {}):
        made = w.shells[name]
        count = len(made['v'])
        made['v'], made['w'] = piece.v[:count].copy(), piece.w[:count]
        made['skin'] = g.Skin(made['v'], made['tri'], made['w'])
    print(f'SOFT WEIGHTS {name}: over {1000. * reach:.0f} mm', flush=True)


def take_sculpt(w, places, radius=.006):
    """Take single scraps of the old sculpt away, triangle by triangle. places: [x, y, z] in the bind pose."""
    b = w.body
    middle = b.v[b.tri].mean(axis=1)
    gone = (np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius) & ~b.head[b.tri].any(axis=1)
    b.gone[gone] = True
    print(f'TAKE SCULPT: {int(gone.sum())} triangles', flush=True)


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


def cuff_takes_in(w, name, coat, along, side, reach=.10, up=.085, gap=.0015, waves=3, pose='stance'):
    """Let a turned linen cuff take in the wide end of the coat sleeve all round. Where the sleeve hangs down one looked into the gap
    between the two, past the ragged edge of the cuff.

    along: what is sewn on the sleeve's end. reach: how far that may stand out. up: metres of the sleeve above the cuff that
    narrow towards it. waves: how round the cuff's edges get.
    """
    b, cuff = w.body, w.named(name)[0]
    rows, cols, _ = cuff.notes['ring']
    table = g.dense(cuff.w)
    p = b.move(cuff.v, table, pose).reshape(rows, cols, 3)
    middle = p.mean(axis=1)
    axis = g.unit(middle[-1] - middle[0])
    first = g.unit(np.cross(axis, (0., 0., 1.)))
    second = np.cross(axis, first)

    def frame(x):
        d = x - middle[0]
        t = d @ axis
        off = np.stack([np.interp(t, (middle - middle[0]) @ axis, (middle - middle[0]) @ k) for k in (first, second)], axis=-1)
        x_, y_ = d @ first - off[..., 0], d @ second - off[..., 1]
        return t, np.hypot(x_, y_), np.arctan2(y_, x_) % (2. * np.pi)

    turn = np.linspace(0., 2. * np.pi, 73)[:-1]
    t, r, a = frame(p)
    even = []
    for k in range(rows):
        order = np.argsort(a[k])
        ring = np.interp(turn, a[k][order], r[k][order], period=2. * np.pi)
        f = np.fft.rfft(ring)
        f[waves + 1:] = 0.
        even.append(np.fft.irfft(f, len(turn)))
    even = np.array(even)
    line = t.mean(axis=1)
    soft = np.stack([np.interp(a[k], turn, even[k], period=2. * np.pi) for k in range(rows)])
    ring = lambda q: .25 * np.roll(q, 1, axis=1) + .5 * q + .25 * np.roll(q, -1, axis=1)
    free = np.maximum(soft + .002, r + .0025)                    # never into the old linen, which it was laid round
    for _ in range(4):
        free = np.maximum(ring(free), free - .002)
        free = np.maximum(free, r + .0025)
    centre = p - (r[..., None] * (np.cos(a)[..., None] * first + np.sin(a)[..., None] * second))
    new = centre + free[..., None] * (np.cos(a)[..., None] * first + np.sin(a)[..., None] * second)
    k = np.clip((rows - .5 - np.arange(rows)) / 1.5, 0., 1.)[:, None, None]   # its end towards the hand stays nearly
    new = g.lerp(p, new + axis * ((line[:, None] - t) * .8)[..., None], k)
    cuff.v = b.unpose(new.reshape(-1, 3), table, pose)
    t, r, a = frame(new)
    wall = np.array([np.interp(turn, a[k][np.argsort(a[k])], r[k][np.argsort(a[k])], period=2. * np.pi) for k in range(rows)])
    line = t.mean(axis=1)
    sewn = [q for q in w.pieces if q.name in along]
    hem = np.concatenate([b.move(q.v, g.dense(q.w), pose) for q in sewn])
    short = np.maximum(line[0] + .012 - frame(hem)[0], 0.)                 # so far the hem has to slip on, to end inside the cuff
    for piece in [w.named(coat)[0], *sewn]:
        table = g.dense(piece.w)
        x = b.move(piece.v, table, pose)
        far = np.linalg.norm(x[:, None] - hem[None], axis=2) if len(x) < 2000 else np.concatenate([np.linalg.norm(q[:, None] - hem[None], axis=2) for q in np.array_split(x, 16)])
        x = x + axis * (short[far.argmin(axis=1)] * g.step(.055, .0, far.min(axis=1)))[:, None]
        t, r, a = frame(x)
        near = (t > line[0] - up) & (t < line[-1] + .02) & (r < .20) & ((table @ b.reach > .5) | (piece in sewn))
        row = np.interp(t, line, np.arange(rows))
        low = np.floor(row).astype(int).clip(0, rows - 2)
        col = a / (2. * np.pi) * len(turn)
        c = col.astype(int) % len(turn)
        at = lambda n: g.lerp(wall[n, c], wall[n, (c + 1) % len(turn)], col - np.floor(col))
        limit = g.lerp(at(low), at(low + 1), row - low) - .003 - gap
        out = np.where(near & (r - limit < reach), np.maximum(r - limit, 0.), 0.) * g.step(line[0] - up, line[0] + .002, t)
        way = g.unit(np.cos(a)[:, None] * first + np.sin(a)[:, None] * second)
        piece.v = b.unpose(x - way * out[:, None], table, pose)
        print(f'CUFF TAKES IN {piece.name}: {int((out > 5e-4).sum())} points, at most {1000. * out.max():.0f} mm', flush=True)


def lay_case(w, group, inward, tilt):
    """Lay the pouch that hangs from a belt tongue on the clothes: `inward` metres towards them at its mouth, and turned by `tilt` degrees
    about it, so that its lower end meets them too. The cords between tongue and pouch follow with the end that holds on to it.
    """
    import strip
    gear = w.ctx.gear
    pick = lambda *names: strip.pick(w.ctx, [f'{group}/{n}' for n in names])
    v = core.vertices(gear)
    sheath, mouth, tongue = pick('Tool sheath'), pick('Reinforced mouth'), pick('Belt tongue')
    case = sheath | mouth | pick('Scissor shank', 'Scissor bow', 'Burnisher handle', 'Haft wire', 'Welt')
    near = lambda p, q: np.linalg.norm(v[p][:, None] - v[q][None], axis=2).min(axis=1)
    stud = pick('Peened stud')
    stud[stud] = near(stud, case) < near(stud, tongue)           # the rivets of pouch and scissors, not the one of the tongue
    case |= stud
    link = pick('Ring lashing', 'Slack thong')
    box = v[sheath] - v[sheath].mean(axis=0)
    out = np.linalg.svd(box, full_matrices=False)[2][2] * [1., 1., 0.]                # its thin side
    out = g.unit(out * np.sign(out @ (v[sheath].mean(axis=0) - v[tongue].mean(axis=0))))
    d, a = v - v[mouth].mean(axis=0), np.radians(tilt)
    off, high = d @ out, d[:, 2]
    move = out * (off * np.cos(a) + high * np.sin(a) - off - inward)[:, None]
    move[:, 2] += high * np.cos(a) - off * np.sin(a) - high
    share = case.astype('d')
    to_case, to_belt = near(link, case), near(link, tongue | pick('Hanger'))
    share[link] = to_belt / np.maximum(to_case + to_belt, 1e-9)
    gear.data.vertices.foreach_set('co', (v + move * share[:, None]).astype('f').ravel())
    gear.data.update()
    print(f'LAY CASE {group}: {int(case.sum())} points, at most {1000. * np.linalg.norm(move[case], axis=1).max():.0f} mm', flush=True)


OWN = {'lay_case': lay_case, 'cuff_takes_in': cuff_takes_in, 'tuck_legs': tuck_legs, 'calm_hem': core.hook(16, 'costume').calm_hem, 'soft_weights': soft_weights, 'take_sculpt': take_sculpt, 'even_weave': even_weave, 'own_sides': own_sides, 'sink': sink, 'set_back': set_back, 'keep_here': keep_here, 'cut_cloth': cut_cloth, 'trim_inside': trim_inside, 'cut_slivers': cut_slivers, 'smooth_rim': smooth_rim, 'lift_over': lift_over,
       'pulled': pulled, 'even_band': even_band, 'clean_collar': clean_collar, 'order': order}
