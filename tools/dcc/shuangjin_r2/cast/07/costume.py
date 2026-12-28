"""A step of 07's own: folds that start at the armpits, the elbows, the yoke rope and the sash."""
import numpy as np

import core
import costume_ties as ties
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


def pulled(w, name, pulls, along=(), over=(), pose='stance', shade=.20, most=.016, soft=()):
    """Folds that start where cloth is held, at a strap, a sash, an armpit or an elbow, and widen and die out on their way.

    pulls: {"at": [x, y, z] in the bind pose, "to": [x, y, z], "count", "base": metres over which they start side by side, "spread": the
    same at their far end, "high": height in metres, "wide": half width of a ridge, "seed"}. name: a shell or a hanging sheet, or
    'body' for old sculpted cloth. along: stitches, patches and collars that go with it. over: pieces that lie on it and hold it down.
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
        go = n * g.dot(go, n)[:, None]                              # straight in or out, or the seam would run in a zigzag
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
            wide = q.get('wide', .014) * (.75 + .7 * at) * np.where(sign * rng.choice((-1., 1.)) > 0., .75, 1.2)      # one flank is steeper
            env = q.get('high', .006) * rng.uniform(.65, 1.) * g.step(0., min(.18, .02 / max(long, .02)), at) * g.step(1., .35, at)
            facing = g.step(-.1, .3, g.dot(n[look], n[look[d.argmin()]]) + .3)
            up[look] = np.maximum(up[look], env * np.exp(-(d / wide) ** 2) * facing)
            down[look] = np.maximum(down[look], .6 * env * np.exp(-((d / wide - 1.75) / .75) ** 2) * facing)
    for one in w.named(list(over)) if over else ():
        q = b.move(one.v, g.dense(one.w), pose)
        for part in np.array_split(np.flatnonzero(up + down > 1e-5), 12):
            if len(part):
                far = np.linalg.norm(x[part, None] - q[None], axis=2).min(axis=1)
                up[part] *= g.step(.004, .022, far)
    high = np.clip(up - down * g.step(0., .5, 1. - up / np.maximum(down, 1e-6)), -most, most)
    for _ in range(3):
        high = np.maximum(high, mean(high[:, None])[:, 0] - .0015)          # no pit where two folds meet
    for _ in range(2):
        high = .6 * high + .4 * mean(high[:, None])[:, 0]
    if body:
        high *= ~b.head & (b.neck < .3)
    move = x[:count] + n * high[:, None] - first
    x[:count] = first
    held = [name] if not body else []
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


def round_hem(w, name, top, low, passes):
    """Let a skirt's hem pass from one leg to the other in a bow. Its weights follow a leg from one column on, and there the hem had a
    corner with a notch in the long step. top, low: heights in the bind pose between which this sets in."""
    piece = w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size, table = rows * cols, g.dense(piece.w)
    old = table[:size].reshape(rows, cols, -1)
    soft = old.copy()
    for _ in range(passes):
        soft[:, 1:-1] = .25 * soft[:, :-2] + .5 * soft[:, 1:-1] + .25 * soft[:, 2:]
    k = g.step(top, low, piece.v[:size, 2]).reshape(rows, cols, 1)
    new = g.lerp(old, soft, k).reshape(size, -1)
    piece.w = np.concatenate((new, new, new[ring]))
    print(f'ROUND HEM {name}: {int((np.abs(new - table[:size]).max(axis=1) > .02).sum())} points', flush=True)


def lay_rope(w, name, on, low, high, sides, gap=.0004, most=.03, pose='stance'):
    """Let a finished rope down on the shoulder where the cloth under it has sunk. low, high: heights in the bind pose where that
    may happen. sides: points round the rope."""
    b, piece = w.body, w.named(name)[0]
    cloth = [w.named(n)[0] for n in on]
    base = np.cumsum([0] + [len(q.v) for q in cloth])
    skin = g.Skin(np.concatenate([b.move(q.v, g.dense(q.w), pose) for q in cloth]), np.concatenate([_triangles(q) + k for q, k in zip(cloth, base)]))
    table, count = g.dense(piece.w), (len(piece.v) - 2) // sides
    p = b.move(piece.v, table, pose)
    ring = p[:count * sides].reshape(count, sides, 3)
    line, home = ring.mean(axis=1), piece.v[:count * sides].reshape(count, sides, 3).mean(axis=1)[:, 2]
    thick = np.linalg.norm(ring - line[:, None], axis=2).mean()
    co, n, _, far = skin.nearest(line)
    air = np.where((home > low) & (home < high), np.clip(far - thick - gap, 0., most), 0.)
    for _ in range(6):                                           # a rope bends softly
        wide = np.pad(air, 1, 'edge')
        air = np.minimum(air, .25 * wide[:-2] + .5 * air + .25 * wide[2:] + .001)
    way = g.unit(co - line)
    move = way * air[:, None]
    piece.v = b.unpose(p + np.concatenate((np.repeat(move, sides, axis=0), move[[0, -1]])), table, pose)
    print(f'LAY ROPE {name}: {int((air > 5e-4).sum())} of {count} rings, by at most {1000. * air.max():.0f} mm, {thick * 1000.:.1f} mm thick', flush=True)


def lash(w, name, prop, across, behind, pole, colour, radius=.0027, rise=.0095, turns=2):
    """Bind upright sticks to a cross pole with turns of cord that cross over the sticks. All of it is one hard thing with the prop.

    across: [from, to] in x that the sticks take up. behind: y of their far side. pole: its y, z and radius. Bind pose, metres.
    """
    held = ties._anchor(w, ['prop', prop])[1]
    y, z, thick = pole
    left, right = across[0] - radius - .0006, across[1] + radius + .0006
    back, front, reach = behind + radius + .0003, y - thick - radius, thick + radius + .0006
    for side in (1., -1.):
        for k in range(turns):
            lift = (k - .5 * (turns - 1)) * 2.1 * radius
            a, b = (left, right) if side > 0. else (right, left)
            far = back + (0. if side > 0. else 1.5 * radius)     # the second pair lies on the first
            path = [(a, far - .004, z - rise + lift), (g.lerp(a, b, .18), far, z - .64 * rise + lift), (g.lerp(a, b, .82), far, z + .64 * rise + lift),
                    (b, far - .004, z + rise + lift), (b, y + .008, z + reach), (g.lerp(b, a, .1), y - .004, z + reach), (g.lerp(b, a, .5), front, z),
                    (g.lerp(b, a, .9), y - .004, z - reach), (a, y + .008, z - reach)]
            line = g.curve(np.array(path), 40, closed=True)
            piece = g.tube(name, 'Rope', line, radius, colour, 6, closed=True, seed=41 + k + int(side), kind='cord')
            w.add(g.rigid(piece, held))
    print(f'LASH {name}: {2 * turns} turns round {prop}', flush=True)


def _bends(rings, turn):
    """New sections for a closed tube, given as [ring, side, xyz]: for every span the places along it, 0 to 1, and the points there.
    The old rings stay. Each side line runs through its old points in a soft curve, and the sections lie close where it bends."""
    count = len(rings)
    step = np.roll(rings, -1, axis=0) - rings
    long = np.linalg.norm(step, axis=2, keepdims=True)
    along = step / long
    before, short = np.roll(along, 1, axis=0), np.roll(long, 1, axis=0)
    lead = g.unit(before * long + along * short)                              # the nearer neighbour counts more
    out = []
    for k in range(count):
        n = (k + 1) % count
        reach = np.minimum(long[k], 1.8 * np.minimum(short[k], long[n]))      # a long span stays calm between its ends

        def curve(t):
            t = np.asarray(t, 'd')[:, None, None]
            return rings[k] + (3. * t ** 2 - 2. * t ** 3) * step[k] + (t ** 3 - 2. * t ** 2 + t) * reach * lead[k] + (t ** 3 - t ** 2) * reach * lead[n]

        t = np.linspace(0., 1., 81)
        middle = curve(t).mean(axis=1)
        way = g.unit(np.diff(middle, axis=0))
        bent = np.r_[0., np.cumsum(np.degrees(np.arccos(np.clip(g.dot(way[1:], way[:-1]), -1., 1.)))), 0.]
        bent[-1] = bent[-2]
        run = np.r_[0., np.cumsum(np.linalg.norm(np.diff(middle, axis=0), axis=1))]
        cuts = int(np.ceil(bent[-1] / turn))
        share = .9 * bent / max(bent[-1], 1e-9) + .1 * run / run[-1]
        at = np.interp(np.arange(1, cuts) / max(cuts, 1), share, t)
        out.append((np.interp(at, t, run / run[-1]), curve(at)))
    return out


def round_skeins(w, piece, sides=6, turn=15.):
    """Give the many-sided loops of old yarn round bends. piece: slot and name, its solids are closed tubes of `sides` points a section.

    turn: degrees that a tube may still bend from one section to the next. The old points keep their place, number, weights and dye, the
    new ones come behind all others and have the weights of their tube.
    """
    import bmesh
    import strip
    gear = w.ctx.gear
    mesh, place = gear.data, core.vertices(gear)
    own, old = strip.pick(w.ctx, [piece]), len(mesh.vertices)
    tri = strip.triangles(mesh)
    label = strip.islands(old, tri)
    three = all(len(f.vertices) == 3 for f in mesh.polygons)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    point = list(bm.verts)
    whole, new, source = bm.verts.layers.int.values(), [], []
    for k in np.unique(label[own]):
        ids = np.flatnonzero(label == k).reshape(-1, sides)
        count = len(ids)
        where = {int(v): (r, s) for r, row in enumerate(ids) for s, v in enumerate(row)}
        lean = {e for v in where for e in point[v].link_edges
                if where[e.verts[0].index][0] != where[e.verts[1].index][0] and where[e.verts[0].index][1] != where[e.verts[1].index][1]}
        bmesh.ops.dissolve_edges(bm, edges=list(lean), use_verts=False)
        for r, (at, points) in enumerate(_bends(place[ids], turn)):
            row, end = [point[v] for v in ids[r]], [point[v] for v in ids[(r + 1) % count]]
            for j, share in enumerate(at):
                last = at[j - 1] if j else 0.
                row = [bmesh.utils.edge_split(bm.edges.get((a, b)), a, float((share - last) / (1. - last)))[1] for a, b in zip(row, end)]
                for s, v in enumerate(row):
                    v.co = points[j][s]
                    v.index = old + len(new)
                    for layer in whole:
                        v[layer] = point[ids[r, s]][layer]
                    new.append(v)
                    source.append(int(ids[r, s]))
                for a, b in zip(row, row[1:] + row[:1]):
                    bmesh.utils.face_split(next(f for f in a.link_faces if b in f.verts), a, b)
    if three:
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    for k, v in enumerate(point + new):
        v.index = k
    bm.verts.sort(key=lambda v: v.index)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    more = len(strip.triangles(mesh)) - len(tri)
    print(f'ROUND SKEINS {piece}: {len(np.unique(label[own]))} tubes, {len(new)} new points behind the old {old}, {more} triangles more', flush=True)


OWN = {'round_skeins': round_skeins, 'lash': lash, 'round_hem': round_hem, 'lay_rope': lay_rope, 'calm_hem': core.hook(16, 'costume').calm_hem, 'shift_gear': shift_gear, 'pulled': pulled, 'order': order}
