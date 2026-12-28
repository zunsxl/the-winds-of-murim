"""The cord sling of the tea factor's caddy, the square corners of her jacket and what her sash holds in, steps only she needs."""
import numpy as np

import core
import costume_ties
import garment as g
import strip


def sling(w, name, group, colour, radius=.0019, ribs=4, seed=21):
    """A knotted silk cord net round a hanging tin: ribs from the foot to the lid, gathered in a knot at the belt loop."""
    v, table = core.vertices(w.ctx.gear), g.weights_of(w.ctx.gear, w.body.names)
    tin = strip.pick(w.ctx, [f'{group}/{n}' for n in ('Lacquer sample caddy', 'Spun brass rim', 'Shouldered tea lid')])
    loop = strip.pick(w.ctx, [f'{group}/Turned belt loop'])
    q, share = v[tin], table[tin].mean(axis=0)
    # The axis of the tin, from its foot to its lid.
    lid = v[strip.pick(w.ctx, [f'{group}/Shouldered tea lid'])].mean(axis=0)
    c = q.mean(axis=0)
    way = g.unit(lid - v[strip.pick(w.ctx, [f'{group}/Lacquer sample caddy'])].mean(axis=0))
    along = (q - c) @ way
    a = g.unit(np.cross(way, (0., 1., 0.)))
    d = np.cross(way, a)
    far = np.linalg.norm(q - c - along[:, None] * way, axis=1)
    high = np.linspace(along.min(), along.max(), 14)
    seen = np.array([far[abs(along - h) < .008].max(initial=0.) for h in high])
    wide = np.interp(high, high[seen > 0.], seen[seen > 0.])
    top = c + way * (along.max() + .016)
    for k in range(ribs):
        turn = 2. * np.pi * (k + .5) / ribs
        out = np.cos(turn) * a + np.sin(turn) * d
        side = c + way * high[:, None] + out * (wide + radius * 1.1)[:, None]
        path = np.concatenate(([c + way * (high[0] - radius)], side[:1] - way * radius, side, [top]))
        path = g.curve(path, 30)
        piece = g.tube(f'{name} rib {k + 1}', 'Rope', path, radius, colour, 6, seed=seed + k, kind='cord')
        w.add(g.rigid(piece, share))
    # Two turns round the lower bar of the loop, and from its front straight down to the knot.
    foot = v[loop] @ way
    bar = v[loop][foot < foot.min() + .008]
    middle = bar.mean(axis=0)
    across = np.linalg.eigh(np.cov((bar - middle).T))[1][:, 2]
    out = g.unit(np.cross(across, way))
    thick = radius * 1.2
    deep, high = (abs((bar - middle) @ k).max() + thick for k in (out, way))
    for k in (-1., 1.):
        turn = np.linspace(0., 2. * np.pi, 16, endpoint=False)[:, None]
        ring = middle + across * thick * k + np.cos(turn) * out * deep + np.sin(turn) * way * high
        w.add(g.rigid(g.tube(f'{name} tie', 'Rope', ring, thick, colour, 6, closed=True, seed=seed + 7, kind='cord'), share))
    ahead = out * np.sign(out @ (middle - w.spine(middle[2:3])[0]))
    path = np.linspace(middle + .8 * ahead * deep - .6 * way * high, top, 8)
    w.add(g.rigid(g.tube(f'{name} hanger', 'Rope', path, radius * 1.5, colour, 6, seed=seed, kind='cord'), share))
    costume_ties.thong(w, f'{name} knot', top, g.unit(top - w.spine(top[2])), way, share, colour, radius, .008, (.045, .035), seed, 'Rope')


def _posed(w, pose, names):
    """These garments as they are worn in a pose, as one surface."""
    points, faces, base = [], [], 0
    for piece in [p for p in w.pieces if p.name in names]:
        ids = np.asarray(piece.faces)
        faces.append(np.concatenate((ids[:, :3], ids[ids[:, 3] >= 0][:, [0, 2, 3]])) + base)
        points.append(w.body.move(piece.v, g.dense(piece.w), pose))
        base += len(piece.v)
    return np.concatenate(points), np.concatenate(faces)


def hang_tin(w, group, sash, cord, before, at, drop, carried, beside=0., room=.0035, above=.004, below=.012, gap=.003, pose='stance'):
    """Draw the belt loop of the hanging tin over the sash, between the knot and the edge of the jacket, and hang the tin plumb below it,
    close to the clothes. The loop stood open in front of the jacket and nothing held it, and the tin leaned.

    All is laid in the pose in which she is seen. cord: what goes round the sash, the loop goes over it. before: the garments in front of
    which the tin hangs. at: metres beside the middle of the body, bind pose. drop: metres from the foot of the loop to the top of the lid. beside: metres that the tin hangs beside it.
    carried: joints that carry loop and tin as one. room: metres the loop gets deeper on either side, so that the sash goes through.
    above, below: metres it is longer than the sash is high. gap: metres from tin to clothes.
    """
    b, gear = w.body, w.ctx.gear
    v = core.vertices(gear)
    pick = lambda *names: strip.pick(w.ctx, [f'{group}/{n}' for n in names])
    every, loop, own = pick('*'), pick('Turned belt loop'), pick('Turned belt loop', 'Peened stud')
    one = np.array([carried.get(n, 0.) for n in b.names])
    one = one / one.sum()
    # The outer side of the sash where the loop goes.
    band, _ = _posed(w, pose, [sash])
    middle = b.move(w.spine(np.array([w.named(sash)[0].v[:, 2].mean()])) + [at, 0., 0.], one[None], pose)[0]
    near = band[(abs(band[:, 0] - middle[0]) < .02) & (band[:, 1] < middle[1])]
    low, high = near[:, 2].min(), near[:, 2].max()
    face = [near[abs(near[:, 2] - z) < .012, 1].min() for z in (low + .012, high - .012)]
    up = g.unit(np.array([0., face[1] - face[0], high - low - .024]))
    side = np.array([1., 0., 0.])
    out = np.cross(side, up)                                             # to the front
    start = np.array([middle[0], .5 * (face[0] + face[1]), .5 * (low + high)])
    lies, _ = _posed(w, pose, [sash, cord])
    lies = lies[(abs(lies[:, 0] - middle[0]) < .016) & (lies[:, 1] < middle[1])]
    far = ((lies - start) @ out).max()
    # The loop in its own axes: through it, across, along.
    q = v[loop]
    c = q.mean(axis=0)
    thin, wide, long = np.linalg.eigh(np.cov((q - c).T))[1].T
    long, thin = long * np.sign(long[2]), thin * np.sign((v[pick('Peened stud')].mean(axis=0) - c) @ thin)
    x, y, z = ((v[own] - c) @ k for k in (thin, np.cross(long, thin), long))
    ahead = loop[own] & (x > .0038)                                      # the bar that lies on the sash
    x = x + room * np.clip(x / .004, -1., 1.)
    x = x - x[ahead].min() + far + .0008
    z = np.interp(z, (z.min(), z.max()), (low - below, high + above)) - start[2]
    new = v.copy()
    new[own] = start + x[:, None] * out + y[:, None] * side + z[:, None] * up
    foot = new[loop][:, 2].min()
    # The tin with its cords, turned upright.
    tin = every & ~own
    lid, can = (v[pick(n)].mean(axis=0) for n in ('Shouldered tea lid', 'Lacquer sample caddy'))
    way = g.unit(lid - can)
    turn = g.unit(np.cross(way, (0., 0., 1.)))
    angle = np.arccos(np.clip(way[2], -1., 1.))
    t = v[tin] - can
    t = t * np.cos(angle) + np.cross(turn, t) * np.sin(angle) + np.outer(t @ turn, turn) * (1. - np.cos(angle))
    top = t[:, 2].max()
    t = t + [middle[0] + beside, start[1] - .2, foot - drop - top]
    cloth = g.Skin(*_posed(w, pose, before))
    hit, _ = cloth.ray(t, np.tile((0., 1., 0.), (len(t), 1)), .5)
    t[:, 1] += np.nanmin(hit[:, 1] - t[:, 1]) - gap
    new[tin] = t
    v[every] = b.unpose(new[every], np.tile(one, (int(every.sum()), 1)), pose)
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    ids = np.flatnonzero(every).tolist()
    for slot in gear.vertex_groups:
        if slot.name in b.names:
            slot.remove(ids)
    for name, much in carried.items():
        (gear.vertex_groups.get(name) or gear.vertex_groups.new(name=name)).add(ids, much / sum(carried.values()), 'REPLACE')
    gear.data.update()
    print(f'HANG TIN {group}: loop {1000. * (high - low + above + below):.0f} mm round {sash}, tin turned upright by {np.degrees(angle):.1f} degrees, '
          f'{1000. * drop:.0f} mm below the loop, {1000. * (start[1] - far - t[:, 1].mean()):.0f} mm in front of the sash', flush=True)


def square_corners(w, name, high=.062, wide=.062, reach=.060):
    """Give the lower front corners of an open jacket a right angle. shell() rounds them, and a facing along the edge then
    turns outward and ends in a point.

    high, wide: how far up the front edge and along the hem the round part goes. reach: how far into the cloth it is evened out.
    """
    b, made = w.body, w.shells[name]
    v, piece = made['v'], next(q for q in w.pieces if q.name == name)
    found = []
    for q in made['loops']:
        p = v[q]
        low = p[:, 2].min()
        if low > v[:, 2].min() + .03:                # a cuff or the neck
            continue
        c = w.spine(low + high)
        for s in (-1., 1.):
            edge = np.flatnonzero((p[:, 2] > low + high) & (p[:, 2] < low + high + .08) & (p[:, 1] < c[1] - .03) & (s * (p[:, 0] - c[0]) > 0.))
            if len(edge) < 4:
                continue
            # The front edge goes on straight down.
            line = [np.polyfit(p[edge, 2], p[edge, k], 1) for k in (0, 1)]
            k = edge[np.argmin(p[edge, 2])]
            way = 1 if p[(k + 1) % len(q), 2] < p[(k - 1) % len(q), 2] else -1
            run = [k]
            while s * (p[run[-1], 0] - np.polyval(line[0], p[run[-1], 2])) < wide or p[run[-1], 2] > low + .5 * high:
                run.append((run[-1] + way) % len(q))
                if len(run) > 60:
                    raise ValueError(f'"{name}" has no lower corner on side {s:+.0f}')
            z = p[run[-1], 2]
            corner = np.array([np.polyval(line[0], z), np.polyval(line[1], z), z])
            old = g.lengths(p[run])
            one, two = np.linalg.norm(corner - p[run[0]]), np.linalg.norm(p[run[-1]] - corner)
            at = old / old[-1] * (one + two)
            at[np.argmin(abs(at - one))] = one
            goal = np.stack([np.interp(at, (0., one, one + two), (p[run[0], j], corner[j], p[run[-1], j])) for j in range(3)], axis=1)
            still = [(run[0] - way * j) % len(q) for j in range(1, 9)] + [(run[-1] + way * j) % len(q) for j in range(1, 9)]
            found.append((np.concatenate((p[run], p[still])), np.concatenate((goal - p[run], np.zeros((len(still), 3))))))
    if len(found) != 2:
        raise ValueError(f'"{name}" has {len(found)} lower front corners, not two')

    def move(x):
        out = np.zeros_like(x)
        for place, shift in found:
            far = np.linalg.norm(x[:, None] - place[None], axis=2)
            k = 1. / (far * far + 1e-7) ** 2
            out += (k @ shift) / k.sum(axis=1)[:, None] * g.step(reach, .25 * reach, far.min(axis=1))[:, None]
        return out

    most = max(np.linalg.norm(shift, axis=1).max() for _, shift in found)
    piece.v = piece.v + move(piece.v)
    if getattr(piece, 'near', None) is not None:
        piece.near = piece.near + move(piece.near)
    v += move(v)                                     # the layer of the body is the same table
    made.update(n=b.vertex_normals(v, made['tri']), skin=g.Skin(v, made['tri'], made['w']))
    b.trees.clear()
    print(f'SQUARE CORNERS {name}: moved by at most {1000. * most:.0f} mm', flush=True)


def hold_in(w, sash, deep=.006, soft=.010, reach=.045):
    """Press what is left of the sculpted clothes behind a sash. Folds of the old robe stood out in front of it.

    deep: how far behind its outer side they end up. soft: above and below the sash this fades out. reach: what stands
    further out is something else, such as a hand.
    """
    b, band = w.body, w.named(sash)[0]
    ids = np.asarray(band.faces)
    tri = np.concatenate((ids[:, :3], ids[ids[:, 3] >= 0][:, [0, 2, 3]]))
    skin, low, high = g.Skin(band.v, tri), band.v[:, 2].min(), band.v[:, 2].max()
    near = np.flatnonzero((b.v[:, 2] > low - soft) & (b.v[:, 2] < high + soft) & (b.arm < .2))
    middle = w.spine(.5 * (low + high))
    way = g.unit((b.v[near] - middle) * [1., 1., 0.])
    hit, _ = skin.ray(middle + (b.v[near] - middle) * [0., 0., 1.] + way * .6, -way, .6)       # the outer side of the sash
    far = g.dot(b.v[near] - hit, way)
    k = g.step(low - soft, low + .002, b.v[near, 2]) * g.step(high + soft, high - .002, b.v[near, 2])
    push = np.where(np.isfinite(far) & (far > -deep) & (far < reach), far + deep, 0.) * k
    v = b.v.copy()
    v[near] -= way * push[:, None]
    print(f'HOLD IN {sash}: {int((push > .0005).sum())} points pressed in by at most {1000. * push.max():.0f} mm', flush=True)
    b.reshape(v)


def _new_rim(piece, made, v, n, move, loop, corners, skin):
    """Make the turned rim of a shell anew where its edge moved: lip, back and the facing inside, as shell() does.

    loop: the edge that moved, by `move`. corners: the points of the two square corners, where the facing is narrower.
    """
    base, t = len(v), made['thick']
    for r in made['loops']:
        m = len(r)
        if r is loop:
            away = g.unit(np.cross(np.roll(v[r], -1, 0) - np.roll(v[r], 1, 0), n[r]))
            tips = np.array(corners)
            deep = np.minimum(.013, .002 + .6 * np.linalg.norm(v[r][:, None] - tips[None], axis=2).min(axis=1))
            close, side, _, _ = skin.nearest(v[r] - away * deep[:, None])
            new = np.concatenate((v[r] + away * t * .45 - n[r] * t * .5, v[r] - n[r] * t, close - side * (t + .003)))
            changed = np.tile(np.linalg.norm(move[r], axis=1) > .0002, 3)
            piece.v[base:base + 3 * m][changed] = new[changed]
        base += 3 * m


def _down_the_edge(grid, row, step, lines, c, low, skin):
    """Rows of the facing from this row down to the hem beside the line of the silk's edge, and their weights. step: 1 for its first end, -1 for its last."""
    s = 1. if grid[row, 1, 0] > c[0] else -1.
    shift = grid[row] - lines[s](grid[row, :, 2])
    count_ = int(np.ceil((grid[row, 1, 2] - low) / .012))
    z = np.linspace(grid[row, 1, 2], low, count_ + 1)[1:]
    new = lines[s](z)[:, None] + shift[None] * [1., 1., 0.]
    own = skin.weigh(lines[s](z))[:, None].repeat(grid.shape[1], axis=1)
    return (new[::-1], own[::-1]) if step == 1 else (new, own)


def built_corners(w, name, facing, colour, stitch, tile='Silk', high=.12, wide=.10, thick=.0028, seed=74):
    """Build the lower front corners of an open jacket and of the facing along it, in place of what the draping left there.

    A hand's breadth higher both hang smooth. From there the silk goes on straight down on the same surface, and the facing
    beside the same line, down to a square cut at the hem. high: how far above the hem this begins, wide: how much of the
    silk beside the edge it takes. Both move with the edge of the silk, so they never part.
    """
    from costume_shell import _topstitch
    b, made, piece = w.body, w.shells[name], next(q for q in w.pieces if q.name == name)
    band = next(q for q in w.pieces if q.name == facing)
    v, tri, low = made['v'], made['tri'], made['v'][:, 2].min()
    q = next(q for q in made['loops'] if v[q, 2].min() < low + .03)
    c, start = w.spine(low + high), v.copy()
    e = g.edges_of(tri)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    rows, cols, _ = band.notes['grid']
    grid, table = band.near[:rows * cols].reshape(rows, cols, 3), g.dense(band.w)[:rows * cols].reshape(rows, cols, -1)
    lines = {}
    for s in (-1., 1.):
        z, front = v[q, 2], (v[q, 1] < c[1] - .03) & (s * (v[q, 0] - c[0]) > 0.)
        part = q[front & (z > low + high) & (z < low + high + .08)]
        fit = [np.polyfit(v[part, 2], v[part, k], 1) for k in (0, 1)]
        edge = lines[s] = lambda z, fit=fit: np.stack((np.polyval(fit[0], z), np.polyval(fit[1], z), z), axis=-1)
        off = v - edge(v[:, 2])
        near = (np.linalg.norm(off[:, :2], axis=1) < wide + .05) & (v[:, 2] < low + high + .08) & (s * (v[:, 0] - c[0]) > -.03)
        smooth = near & (v[:, 2] > low + high)
        far = off[smooth & (np.linalg.norm(off[:, :2], axis=1) > .04)].mean(axis=0)
        along = g.unit(far * [1., 1., 0.])                                    # from the edge into the cloth
        out = np.array([along[1], -along[0], 0.])
        x, d, h = off @ along, off @ out, v[:, 2] - low - high
        terms = lambda x, h: np.stack((x, x * x, x ** 3, h * x, h * x * x), axis=-1)
        bend = np.linalg.lstsq(terms(x[smooth], h[smooth]), d[smooth], rcond=None)[0]
        # The rounded corner becomes a square one, and the points inside spread evenly.
        k = np.flatnonzero(near)
        flat = np.stack((np.maximum(x, 0.), v[:, 2]), axis=1)
        rim = np.zeros(len(v), bool)
        rim[q] = True
        lower = rim & near & (v[:, 2] < low + high)
        cut = lower & (x < v[:, 2] - low)                                    # nearer to the front edge than to the hem
        flat[cut, 0] = 0.
        flat[lower & ~cut, 1] = low
        order = [j for j in q if lower[j]]
        corner = min(order, key=lambda j: flat[j, 0] + flat[j, 1] - low)
        flat[corner] = 0., low
        free = near & ~rim & (v[:, 2] < low + high) & (x < wide)
        for _ in range(150):
            mean = np.stack([np.bincount(e[:, 0], flat[e[:, 1], j], len(v)) + np.bincount(e[:, 1], flat[e[:, 0], j], len(v)) for j in (0, 1)], axis=1) / count
            flat[free] = mean[free]
        goal = edge(flat[:, 1]) + flat[:, :1] * along + (terms(flat[:, 0], flat[:, 1] - low - high) @ bend)[:, None] * out
        much = near * g.step(low + high + .01, low + high - .03, v[:, 2]) * g.step(wide, .6 * wide, x)
        v[k] = g.lerp(v[k], goal[k], much[k, None])
    n = b.vertex_normals(v, tri)
    move = v - start
    piece.v = piece.v + move[made['owner']]
    skin = g.Skin(v, tri, made['w'])
    _new_rim(piece, made, v, n, move, q, [lines[s](low) for s in lines], skin)
    made.update(n=n, skin=skin)
    # The facing: above it stays, below it goes on beside the same line.
    height = grid[:, 1, 2]
    top = low + high + .035
    middle = int(np.argmax(height))
    keep = np.flatnonzero((height > top) | (np.arange(rows) > middle - 3) & (np.arange(rows) < middle + 3))
    first, last = keep.min(), keep.max()
    ends = [_down_the_edge(grid, row, step, lines, c, low, skin) for row, step in ((first, 1), (last, -1))]
    p = np.concatenate((ends[0][0], grid[first:last + 1], ends[1][0]))
    share = np.concatenate((ends[0][1], table[first:last + 1], ends[1][1]))
    one, two = len(ends[0][0]), len(p) - len(ends[1][0])
    for at in (one, two):                                                     # no kink and no jump where they meet
        k = np.arange(max(at - 4, 1), min(at + 4, len(p) - 1))
        for _ in range(8):
            p[k] = .5 * p[k] + .25 * (p[k - 1] + p[k + 1])
            share[k] = .5 * share[k] + .25 * (share[k - 1] + share[k + 1])
    rows = len(p)
    x = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2).mean(axis=0))]
    u, line = np.tile(x, (rows, 1)), np.tile(g.lengths(p[:, 1:2])[:, :1], (1, cols))
    old = [r for r in w.pieces if r.name == facing or r.name.startswith(facing + ' ')]
    w.pieces[:] = [r for r in w.pieces if r not in old]
    piece = g.sheet(facing, tile, p, u, line, g.paint(p, colour, seed, mottle=.06), thick, .0005, wear=.15, kind='trim', out=b.joint('neck_01') - (0., 0., .12))
    w.add(g.spread(piece, share))
    _topstitch(w, facing, p, piece, share, (1.15, cols - 1.45), stitch, seed)
    b.trees.clear()
    print(f'BUILT CORNERS {name}: silk moved by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm, {facing} goes on {one} rows down to {low:.3f}', flush=True)


def slim_ankles(w, low, high, much=.004):
    """Draw the skin of the shins in where the trouser ends hide it. In a long stride specks of it came through the cuff.

    low: height of the trouser ends, the skin below them stays. high: up to where the skin goes.
    """
    b, v = w.body, w.body.v.copy()
    for tail in ('_l', '_r'):
        mine = np.flatnonzero((b.share('thigh', 'calf', tail=tail) > .5) & (v[:, 2] > low) & (v[:, 2] < high + .01))
        at = np.arange(low, high + .011, .008)
        rows = [v[mine][abs(v[mine, 2] - z) < .008, :2] for z in at]
        middle = np.array([(q.min(axis=0) + q.max(axis=0)) / 2. if len(q) > 5 else [np.nan] * 2 for q in rows])
        good = np.isfinite(middle[:, 0])
        off = v[mine, :2] - np.stack([np.interp(v[mine, 2], at[good], middle[good, k]) for k in (0, 1)], axis=1)
        v[mine, :2] -= off / np.maximum(np.linalg.norm(off, axis=1), 1e-6)[:, None] * (much * g.step(low + .002, low + .010, v[mine, 2]))[:, None]
    print(f'SLIM ANKLES by {1000. * np.linalg.norm(v - b.v, axis=1).max():.0f} mm between {low} and {high}', flush=True)
    b.reshape(v)


OWN = {'sling': sling, 'hang_tin': hang_tin, 'square_corners': square_corners, 'hold_in': hold_in, 'built_corners': built_corners, 'slim_ankles': slim_ankles}
