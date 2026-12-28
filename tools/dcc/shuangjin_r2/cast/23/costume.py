"""Steps of 23's own: the back below the short cape, and the sling of the rack over the rolled edge of the cape.

In the sculpt the old cape was the back, and only the inside of the smock hung there.
"""
import numpy as np

import core
import costume_shell
import costume_ties as ties
import garment as g
import pose
import strip


def inside_off(w, low=1.08, high=1.34, reach=.85):
    """Drop faces of the sculpt at the back that look inward, and the crumbs that then hang alone. The gore pieces close the back."""
    b = w.body
    v = b.v[b.tri]
    c = v.mean(axis=1)
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    out = c - w.spine(c[:, 2])
    out[:, 2] = 0.
    out = g.unit(out)
    here = (c[:, 2] > low) & (c[:, 2] < high) & (out[:, 1] > .1) & (b.arm[b.tri].max(axis=1) < reach)
    gone = here & (g.dot(n, out) < -.05) & ~b.gone
    b.gone |= gone
    print(f'INSIDE OFF {gone.sum()} faces', flush=True)


def _clear_of(path, tops, gap, low, rounds=30):
    """Move a line square off the pieces it lies on until it is clear of all of them. Below the height `low` it stays."""
    here = np.zeros(len(path), bool)
    for k in range(rounds):
        for top in tops:
            _, n, _, d = top.nearest(path)
            near = (d < gap) & (d > -.02) & (path[:, 2] > low)
            path = np.where(near[:, None], path + n * (gap - d)[:, None], path)
            here |= near
        if k < rounds - 6:                                      # smooth between, never at the end
            some = np.flatnonzero((np.convolve(here, np.ones(5), 'same') > 0.) & (path[:, 2] > low))
            some = some[(some > 0) & (some < len(path) - 1)]
            way = g.unit(path[some + 1] - path[some - 1])
            move = .25 * (path[some - 1] + path[some + 1]) - .5 * path[some]
            path[some] += move - way * g.dot(move, way)[:, None]      # across only, so that the knot keeps its place
    return path


def _ease_line(path, tops, gap, bend=26., wide=4, rounds=140):
    """Take the sharp corners out of a line, where it comes off the hem of a cloth or doubles back before its end. Both ends stay.

    bend: degrees from one part to the next that may remain. wide: points beside a corner that give way with it. gap: metres that a
    point keeps to the pieces `tops`, or as much as it had.
    """
    path = path.copy()
    keep = [np.minimum(top.nearest(path)[3], gap) for top in tops]
    for _ in range(rounds):
        way = g.unit(np.diff(path, axis=0))
        sharp = np.zeros(len(path))
        sharp[1:-1] = np.einsum('ij,ij->i', way[1:], way[:-1]) < np.cos(np.radians(bend))
        if not sharp.any():
            break
        some = np.flatnonzero(np.convolve(sharp, np.ones(2 * wide + 1), 'same') > 0.)
        some = some[(some > 0) & (some < len(path) - 1)]
        path[some] = .5 * path[some] + .25 * (path[some - 1] + path[some + 1])
        for top, least in zip(tops, keep):
            _, n, _, d = top.nearest(path[some])
            path[some] += n * np.clip(least[some] - d, 0., .0035)[:, None]
    return path


def rope_on(w, over, rolled, columns=12, low=1.3, clear=.001, **rest):
    """rope() that lies on a rolled edge as well. rolled: that piece, a tube of so many `columns`. low: only above this height does the
    edge count, metres in the bind pose. clear: metres between rope and cloth on top of rope()'s own gap.
    """
    roll = w.named(rolled)[0]
    roll.notes['ring'] = (len(roll.v) - 2) // columns, columns, None
    usual = ties._on_top

    def laid(b, path, tops, skin, gap):
        path = usual(b, path, tops[:-1], skin, gap)              # the line as it lies without the rolled edge
        path = _clear_of(usual(b, path, tops, skin, gap), tops, gap + clear, low)
        rest = np.flatnonzero(path[:, 2] > low)[-1]              # from there on it runs down over the hem to its end
        path[rest:] = _ease_line(path[rest:], [skin, *tops], gap)
        return path

    ties._on_top = laid
    try:
        ties.rope(w, over=[*over, rolled], **rest)
    finally:
        ties._on_top = usual


def _windings(wood, gear, along, turns, out):
    """The line of a rope wound round a square timber. wood: its points, gear: skin of all gear, out: metres off both."""
    middle = .5 * (wood.min(axis=0) + wood.max(axis=0))
    axes = np.linalg.svd(wood - wood.mean(axis=0), full_matrices=False)[2]
    up = axes[np.argmax(abs(axes[:, 2]))]
    up = up * np.sign(up[2])
    back = g.unit(np.cross(up, (1., 0., 0.)))
    back = back * np.sign(back[1])
    half = [np.abs((wood - middle) @ a).max() for a in (back, up)]
    phi = np.linspace(0., 2. * np.pi * turns, 20 * turns + 1)
    square = lambda a: (np.sign(a) * np.abs(a) ** .55)[:, None]
    path = middle - square(np.cos(phi)) * back * (half[0] + out) - square(np.sin(phi)) * up * (half[1] + out)
    x = np.interp(phi, [0., phi[-1]], along)
    for _ in range(4):                                                # over the lashing of the poles, the turns stay side by side
        path[:, 0] = x
        path = g.clear(path, gear, out, .02, 1)
    path[:, 0] = x
    return path


def wind_round(w, name, prop, along, turns=3, radius=.0052, tile='Leather', colour='3A2B1E', seed=74):
    """Wind the lower hitch of a rope round the wood that it is tied to. rope() winds it round the rope itself, and that lay on the
    body's side of the crosspiece: from behind the rope seemed to end in the air.

    name: the hitch, prop: the wood, along: [from, to] in x, bind pose, from the place where the rope comes down.
    """
    hitch = min(w.named(name), key=lambda q: q.v[:, 2].mean())
    v = core.vertices(w.ctx.gear)
    wood = v[strip.pick(w.ctx, [prop])]
    wood = wood[abs(wood[:, 2] - hitch.v[:, 2].mean()) < .07]
    path = _windings(wood, g.Skin(v, pose.triangles(w.ctx.gear)), along, turns, radius + .0008)
    new = g.tube(name, tile, path, radius, colour, 6, seed=seed, kind='cord')
    new = g.rigid(new, g.dense(hitch.w)[0])
    w.pieces = [new if q is hitch else q for q in w.pieces]
    print(f'WIND ROUND {name}: {turns} windings round {prop}, {len(wood)} points of wood', flush=True)


def draw_in_cape(w, arm=((-.05, .115), (.04, .092), (.14, .078), (.27, .070)), end=.30, low=1.10, high=1.40, share=35.):
    """Draw the sculpted cape in to the arms and the trunk, so that a smock can be cut over it. Head and neck stay.

    arm: [metres down the arm, radius] rows, the thickest that is left there. end: how far down the arm. low, high: heights between
    which the trunk is drawn in to the inner `share` percent of what lies in each direction.
    """
    b = w.body
    v = b.v.copy()
    s, _, far = costume_shell._arm(w, v)
    on_arm = b.arm
    side = np.where(v[:, 0] > 0., 0, 1)
    a, c = (np.array([b.joint(n + t) for t in ('_l', '_r')])[side] for n in ('upperarm', 'hand'))
    way = g.unit(c - a)
    axis = a + way * s[:, None]
    free = ~b.head * g.step(.55, .30, b.neck)
    # What hangs between arm and trunk is gathered in the armpit, or the smock would get wings.
    pit = np.array([b.joint('upperarm' + t) for t in ('_l', '_r')])[side] + np.where(side == 0, 1., -1.)[:, None] * [-.022, 0., 0.] - [0., 0., .085]
    under = g.dot(v - axis, g.unit(np.cross(way, np.cross([0., 0., -1.], way))))
    web = free * g.step(.10, .22, on_arm) * g.step(.86, .74, on_arm) * g.step(.062, .080, under) * g.step(1.0, 1.06, v[:, 2])
    v += (pit + (v - pit) * .06 - v) * web[:, None]
    s, _, far = costume_shell._arm(w, v)
    axis = a + way * s[:, None]
    much = np.minimum(np.interp(s, *np.array(arm, 'd').T) / np.maximum(far, 1e-6), 1.)
    k = free * g.step(.35, .55, on_arm) * g.step(end, end - .05, s)
    v += (axis - v) * (k * (1. - much))[:, None]
    middle = w.spine(v[:, 2])
    out = (v - middle) * [1., 1., 0.]
    r, turn = np.linalg.norm(out, axis=1), np.arctan2(out[:, 0], -out[:, 1])
    trunk = (on_arm < .45) & (v[:, 2] > low - .03) & (v[:, 2] < high + .03)
    turns, rows = np.linspace(-np.pi, np.pi, 25)[:-1], np.arange(low - .02, high + .03, .02)
    inner = np.full((len(rows), 24), np.nan)
    for i, z in enumerate(rows):
        for j, t in enumerate(turns):
            near = trunk & (abs(v[:, 2] - z) < .02) & (np.cos(turn - t) > np.cos(np.radians(11.)))
            if near.sum() > 4:
                inner[i, j] = np.percentile(r[near], share)
    for row in inner:
        good = np.isfinite(row)
        row[~good] = np.interp(turns[~good], turns[good], row[good], period=2. * np.pi)
    for _ in range(3):
        inner = .5 * inner + .25 * (np.roll(inner, 1, 1) + np.roll(inner, -1, 1))
        inner[1:-1] = .5 * inner[1:-1] + .25 * (inner[:-2] + inner[2:])
    at = np.clip((v[:, 2] - rows[0]) / .02, 0., len(rows) - 1.001)
    i, f = at.astype(int), at % 1.
    x = (turn + np.pi) / (2. * np.pi) * 24.
    j, h = np.floor(x).astype(int) % 24, x % 1.
    most = (1. - f) * ((1. - h) * inner[i, j] + h * inner[i, (j + 1) % 24]) + f * ((1. - h) * inner[i + 1, j] + h * inner[i + 1, (j + 1) % 24])
    k = trunk * free * g.step(low - .03, low, v[:, 2]) * g.step(high + .03, high - .02, v[:, 2])
    v -= out * (k * (1. - np.minimum(most / np.maximum(r, 1e-6), 1.)))[:, None]
    move = np.linalg.norm(v - b.v, axis=1)
    b.reshape(v)
    print(f'DRAW IN CAPE: {int((move > .002).sum())} points, by at most {1000. * move.max():.0f} mm', flush=True)


def unpinch_torn(w, name, **rules):
    """unpinch(), and then the fringe moves with the last row of the cloth, point by point."""
    piece = w.named(name)[0]
    rows, cols, _ = piece.notes['grid']
    last = np.arange((rows - 1) * cols, rows * cols)
    before = piece.v[last].copy()
    shared.unpinch(w, name, **rules)
    move, table = piece.v[last] - before, g.dense(piece.w)[last]
    for fray in w.pieces:
        if fray.name == name + ' fray':
            own = len(fray.v) // 3
            pick = np.unique(np.r_[np.arange(0, cols, round((cols - 1) / (own - 1))), cols - 1])
            fray.v, fray.w = fray.v + np.tile(move[pick], (3, 1)), np.tile(table[pick], (3, 1))


def torn_holes(w, name, holes, seed=3):
    """Worn through places in a sheet, [across 0-1, down 0-1, half width m, half height m] each. The points beside a hole move on to
    its edge, so that no steps of the mesh show, and the cloth has a thickness there.
    """
    piece = w.named(name)[0]
    rows, cols, _ = piece.notes['grid']
    size, count = rows * cols, (rows - 1) * (cols - 1)
    uv = np.empty((size, 2))
    uv[piece.faces[:count].ravel()] = piece.uv[:count].reshape(-1, 2)
    flat = uv - uv.min(axis=0)
    wide, long = flat.max(axis=0)
    ragged = 1. + .22 * g.noise(flat, .022, seed) + .12 * g.noise(flat, .009, seed + 1)
    far = np.min([np.hypot((flat[:, 0] - x * wide) / rx, (flat[:, 1] - y * long) / ry) * ragged for x, y, rx, ry in holes], axis=0)
    inside = (far < 1.).reshape(rows, cols)
    table = g.dense(piece.w).copy()
    v, near, at = piece.v.copy(), piece.near.copy(), uv.copy()
    for i, j in np.argwhere(inside):
        beside = [(i + a, j + c) for a in (-1, 0, 1) for c in (-1, 0, 1) if 0 <= i + a < rows and 0 <= j + c < cols and not inside[i + a, j + c]]
        if beside:
            k, q = i * cols + j, max((far[x * cols + y], x * cols + y) for x, y in beside)[1]
            t = (1. - far[k]) / (far[q] - far[k])
            at[k] = g.lerp(uv[k], uv[q], t)
            for o in (0, size):
                v[k + o], near[k + o], table[k + o] = (g.lerp(a[k + o], a[q + o], t) for a in (piece.v, piece.near, table))
    open_ = (inside[:-1, :-1] & inside[1:, :-1] & inside[:-1, 1:] & inside[1:, 1:]).ravel()
    faces, look = piece.faces.copy(), piece.uv.copy()
    look[:2 * count] = at[faces[:2 * count] % size]
    piece.dye[:size, 3] = np.maximum(piece.dye[:size, 3], .8 * g.step(1.9, 1., far))
    own = faces[:count]
    edge = {}
    for f in own[~open_]:
        for a, c in zip(f, np.roll(f, -1)):
            edge[a, c] = True
    gone = {(a, c) for f in own[open_] for a, c in zip(f, np.roll(f, -1))}
    rim = np.array([(c, a, a + size, c + size) for a, c in edge if (c, a) in gone], int).reshape(-1, 4)
    keep = ~np.r_[open_, open_, np.zeros(len(faces) - 2 * count, bool)]
    piece.faces, piece.uv = np.concatenate((faces[keep], rim)), np.concatenate((look[keep], at[rim % size] + [0., .0015]))
    piece.v, piece.near, piece.w = v, near, table
    # Torn threads all round each hole: the mesh is coarser than a tear.
    import costume
    after = {a: c for c, a, *_ in rim[:, [0, 1]].tolist()}
    middle = v[:size].mean(axis=0)
    n = g.normals(v[:size].reshape(rows, cols, 3)).reshape(-1, 3)
    n *= np.sign(np.sum(np.einsum('ij,ij->i', n, (v[:size] - v[size:2 * size]))))
    while after:
        loop = [next(iter(after))]
        while loop[-1] in after:
            loop.append(after.pop(loop[-1]))
        if len(loop) < 5:
            continue
        ring = np.array(loop)
        line = g.resample(v[ring][:, None], np.linspace(0, len(ring) - 1, 3 * len(ring)), np.zeros(1))[:, 0]
        table_ = g.resample(table[ring][:, None], np.linspace(0, len(ring) - 1, 3 * len(ring)), np.zeros(1))[:, 0].clip(0.)
        tint = g.resample(piece.dye[ring][:, None], np.linspace(0, len(ring) - 1, 3 * len(ring)), np.zeros(1))[:, 0].clip(0., 1.)
        centre, up = line.mean(axis=0), g.unit(n[ring].mean(axis=0))
        inwards = centre - line
        inwards = g.unit(inwards - up * (inwards @ up)[:, None])
        p = np.stack((line - inwards * .010, line))
        run = np.tile(g.lengths(line), (2, 1))
        w.add(costume.fringe(name + ' hole fray', p, run, np.stack((tint, tint)), np.stack((table_, table_)) / table_.sum(axis=1)[None, :, None], centre - up, seed, .003, 'torn', .024))
    print(f'TORN HOLES {name}: {int(open_.sum())} cells open, {len(rim)} edges', flush=True)


shared = core.hook(16, 'costume')

# One step for several people: folds that start under the belt.
OWN = {'wind_round': wind_round, 'draw_in_cape': draw_in_cape, 'pulled_folds': shared.pulled_folds, 'tuck_top': shared.tuck_top, 'keep_under': shared.keep_under, 'unpinch_torn': unpinch_torn, 'torn_holes': torn_holes, 'inside_off': inside_off, 'rope_on': rope_on}
