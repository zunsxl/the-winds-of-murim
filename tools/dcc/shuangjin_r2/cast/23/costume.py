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


def lift_off(w, name, on, gap=.008, soft=.003, reach=.045, rounds=6, top=(8, 13), seed=61, pose='stance'):
    """Bring a draped cloth out of the garment under it, where it hangs over a shoulder and has sunk into the sleeve.

    The other steps clear a cloth only where it is up to 3 cm inside, and its hem lay outside again: the sleeve stood through the cape as a
    lobe with a smooth edge. Every point comes to lie `gap` or a little more off the garment, and is evened out with its neighbours. What already hangs
    farther off stays where it is. Put it before the holes are torn, and give it all that is sewn to the cloth: its fringe goes with it.

    gap: metres between the two, soft: metres over which it leaves its old line. reach: how deep it may have sunk. top: down to the
    first of these rows, where it is rolled round the neck, nothing moves, and from the second on everything may.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, _ = piece.notes['grid']
    size, table, made = rows * cols, g.dense(piece.w), w.shells[on]
    skin = g.Skin(b.move(made['v'], made['w'], pose), made['tri'])
    p = b.move(piece.v, table, pose)
    old = .5 * (p[:size] + p[size:2 * size])
    y, x = np.indices((rows, cols)) * .011
    need = gap + .003 * g.noise(np.stack((x, y), axis=-1).reshape(-1, 2), .045, seed).clip(0.)      # not like a second skin
    mid, free = old.copy(), g.step(*top, np.repeat(np.arange(rows), cols).astype('d'))

    def out(mid):
        _, n, _, d = skin.nearest(mid)
        aim = need + soft * np.logaddexp(0., np.clip((d - need) / soft, -40., 40.))
        return mid + n * np.where((d > -reach) & (d < need + 3. * soft), aim - d, 0.)[:, None] * free[:, None], d

    first = None
    for turn in range(rounds):
        mid, d = out(mid)
        first = d if first is None else first
        much = (np.linalg.norm(mid - old, axis=1) > .004).reshape(rows, cols).astype('d')
        for _ in range(3):                                     # the points beside a lifted place give way too
            wide = np.pad(much, 1)
            much = np.maximum(much, .75 * np.max([wide[:-2, 1:-1], wide[2:, 1:-1], wide[1:-1, :-2], wide[1:-1, 2:]], axis=0))
        much *= free.reshape(rows, cols)
        much[-1] *= .25                                        # the torn line of the hem stays torn
        q = mid.reshape(rows, cols, 3)
        for _ in range(4):
            wide = np.pad(q, ((1, 1), (1, 1), (0, 0)), 'edge')
            q = q + (.7 * much)[..., None] * (.25 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]) - q)
        mid = q.reshape(-1, 3)
    mid, _ = out(mid)
    move = mid - old
    before, near = piece.v.copy(), piece.near[:size].copy()
    piece.v = b.unpose(p + np.concatenate((move, move, move[piece.notes['grid'][2]])), table, pose)
    piece.near = piece.near + piece.v - before
    for j in [j for j, a in enumerate(b.layers) if a[0].shape == near.shape and abs(a[0] - near).max() < 5e-4]:
        g.wear_layer(b, piece.near[:size].reshape(rows, cols, 3), table[:size].reshape(rows, cols, -1), b.layers[j][3])
        b.layers[j] = b.layers.pop()
    b.trees.clear()
    shift = piece.v[:size] - before[:size]
    for fray in w.pieces:                                      # each thread with the point of the hem beside it
        if fray.name == name + ' fray':
            last = before[size - cols:size]
            beside = np.array([np.linalg.norm(last - q, axis=1).argmin() for q in fray.v])
            fray.v = fray.v + shift[size - cols:][beside]
    print(f'LIFT OFF {name}: {int((first < 0.).sum())} points were inside {on}, the deepest {-1000. * first[first > -reach].min():.0f} mm. Moved by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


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


def _round(rows, passes):
    """Even out values round the body, first axis the direction."""
    for _ in range(passes):
        rows = .5 * rows + .25 * (np.roll(rows, 1, 0) + np.roll(rows, -1, 0))
    return rows


def seat_hem(w, names, sash, belt, skins=(), deep=.075, inside=.0045, gap=.006, slope=.55, most=.022):
    """The skirt starts under the hem of the waist cloth all round, and that hem is one calm line.

    The hip pushed the tops of the panels out past the narrower sash, and its lower edge ran in small waves between them. Now the
    hem of the sash widens over the hip, and the panels are drawn in behind it. Panels that overlap keep their order, because each
    direction is pressed together as a whole. Their tops move with the sash.

    belt: what covers the upper end of the change. skins: garments the panels must clear beside the body. deep: metres below the
    hem over which the panels come back to their old place. inside: metres behind the hem. slope: metres outwards per metre down.
    most: metres the hem may widen.
    """
    b, band, strap = w.body, w.named(sash)[0], w.named(belt)[0]
    middle = b.joint('pelvis') * [1., 1., 0.]
    turns = np.linspace(-np.pi, np.pi, 121)[:-1]
    turn, far = lambda q: np.arctan2(q[:, 0], -q[:, 1]), lambda q: np.hypot(q[:, 0], q[:, 1])
    slot = lambda q: np.round((turn(q) + np.pi) / (2. * np.pi) * 120.).astype(int) % 120

    def reach(q, percent, wide=1):
        """That percentile of the distance from the middle, round the body. Directions without a point take their neighbours'."""
        at, r = slot(q), far(q)
        out = np.full(120, np.nan)
        for k in range(120):
            near = np.abs((at - k + 60) % 120 - 60) <= wide
            if near.any():
                out[k] = np.percentile(r[near], percent)
        good = np.isfinite(out)
        return np.interp(turns, turns[good], out[good], period=2. * np.pi) if good.any() else np.zeros(120)

    def read(table, q):
        x = (turn(q) + np.pi) / (2. * np.pi) * 120.
        k, t = np.floor(x).astype(int) % 120, x % 1.
        return table[k] * (1. - t) + table[(k + 1) % 120] * t

    q = band.v - middle
    at = slot(q)
    low = np.array([q[np.abs((at - k + 60) % 120 - 60) <= 2, 2].min() for k in range(120)])
    waves = np.stack([np.ones(120), np.cos(turns), np.sin(turns), np.cos(2. * turns), np.sin(2. * turns)], axis=1)
    line = waves @ np.linalg.lstsq(waves, low, rcond=None)[0]                     # as high as before, without the small waves
    under = strap.v[:, 2].min()
    hem = reach(q[q[:, 2] < read(low, q) + .006], 60., 2)
    old = [w.named(n)[0] for n in names]
    points = [p.v - middle for p in old]
    every = np.concatenate(points)
    flesh = [b.v[np.unique(b.tri[~b.gone])] - middle] + [w.named(n)[0].v - middle for n in skins]
    flesh = np.concatenate(flesh)
    flesh = flesh[(np.abs(flesh[:, 2] - read(line, flesh)) < .02) & (far(flesh) < .24)]
    inner = _round(reach(flesh, 97.), 2)
    wide = np.clip(np.maximum(inner + gap, reach(every[np.abs(every[:, 2] - read(line, every)) < .008], 95.) + inside - .004), hem, hem + most)
    wide = _round(np.maximum(wide, _round(wide, 4)), 10)
    # The sash: from the belt down to its hem it leans out, and the hem comes to the line.
    much = g.step(under + .004, line.mean() + .004, q[:, 2])
    more = np.maximum(read(wide - _round(hem, 3), q), 0.) * much
    drop = read(line - low, q) * much
    band.v = band.v + q * [1., 1., 0.] / np.maximum(far(q), 1e-6)[:, None] * more[:, None] + drop[:, None] * [0., 0., 1.]
    # The panels: at each height the span between the innermost and the outermost cloth is pressed in behind the sash.
    heights = np.arange(-.04, deep + .011, .01)
    sizes = [int(np.prod(p.notes['grid'][:2])) for p in old]
    middles = [.5 * (p[:n] + p[n:2 * n]) for p, n in zip(points, sizes)]
    every = np.concatenate(middles)
    down, over = read(line, every) - every[:, 2], band.v - middle
    fall = read(line, over) - over[:, 2]
    outer, core_, lid = (np.zeros((120, len(heights))) for _ in range(3))
    for k, h in enumerate(heights):
        ring = every[np.abs(down - h) < .009]
        outer[:, k], core_[:, k] = (reach(ring, 100., 2), reach(ring, 0., 2)) if len(ring) else (outer[:, k - 1], core_[:, k - 1])
        lid[:, k] = wide if h > -.004 else np.minimum(wide, reach(over[np.abs(fall - h) < .007], 10., 2))
    even = lambda t: .5 * _round(t, 4) + .25 * (_round(np.c_[t[:, :1], t[:, :-1]], 4) + _round(np.c_[t[:, 1:], t[:, -1:]], 4))
    outer, core_ = even(outer), even(core_)
    goal = np.minimum(outer, lid - inside + slope * np.maximum(heights - .002, 0.)[None])
    floor = np.minimum(core_, goal - .5 * (outer - core_))
    for piece, mid in zip(old, middles):
        rows, cols, ring = piece.notes['grid']
        r, h = far(mid), read(line, mid) - mid[:, 2]
        x = np.clip((h - heights[0]) / .01, 0., len(heights) - 1.001)
        k, t = x.astype(int), x % 1.
        a, c, e, f, top = ((1. - t) * _rows(table, mid, k, turn) + t * _rows(table, mid, k + 1, turn) for table in (core_, outer, floor, goal, lid))
        new = np.minimum(e + (r - a) * (f - e) / np.maximum(c - a, 1e-4), r)
        less = ((r - new) * g.step(deep, .35 * deep, h)).reshape(rows, cols)
        for turn_ in range(6):
            wider = np.pad(less, 1, 'edge')
            less = .5 * less + .125 * (wider[:-2, 1:-1] + wider[2:, 1:-1] + wider[1:-1, :-2] + wider[1:-1, 2:])
        less = np.maximum(less.ravel(), np.where(h < .004, r - top + inside, 0.))
        move = -mid * [1., 1., 0.] / np.maximum(r, 1e-6)[:, None] * less[:, None]
        hold = np.tile((.92 * g.step(.055, .008, h))[:, None], (2, 1))
        move, hold = (np.concatenate((q, q[ring])) for q in (np.tile(move, (2, 1)), hold))
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        piece.w = g.lerp(g.dense(piece.w), g.Skin(band.v, _faces(band), g.dense(band.w)).weigh(piece.v), hold)
        print(f'SEAT HEM {piece.name}: by at most {1000. * less.max():.0f} mm', flush=True)
    # What is left of the clay under the skirt must not stand out of it now.
    count = np.cumsum([0] + [len(p.v) for p in old])
    cover = g.Skin(np.concatenate([p.v for p in old]), np.concatenate([_faces(p) + k for p, k in zip(old, count)]))
    q = b.v - middle
    fall = read(line, q) - q[:, 2]
    near = np.flatnonzero((fall > -.004) & (fall < deep) & (far(q) < .24))
    out = q[near] * [1., 1., 0.] / np.maximum(far(q[near]), 1e-6)[:, None]
    hit = cover.ray(b.v[near] + out * .10, -out, .13)[0]
    bare = np.zeros(len(b.v), bool)
    bare[near] = g.dot(hit - b.v[near], out) < .003                               # nothing covers it by 3 mm
    lost = bare[b.tri].any(axis=1) & ~b.gone
    b.gone = b.gone | lost
    print(f'SEAT HEM clay: {int(lost.sum())} triangles go', flush=True)
    print(f'SEAT HEM {sash}: {1000. * more.max():.0f} mm wider at most, its line moved by at most {1000. * np.abs(drop).max():.0f} mm', flush=True)


def drop_clay(w, at, near=.012, most=1500):
    """Take away what is left of an old strap of the clay: single islands of triangles that lie on the new clothes and end nowhere.

    at: a place on each island, in the bind pose. most: an island with more triangles than this stays, for it is no leftover.
    """
    b = w.body
    b.conceal()                                                 # only what stays after this cuts the strap off from the body
    left = np.flatnonzero(~b.gone)
    tri = b.tri[left]
    _, same = np.unique(np.round(b.v * 1e5).astype('q'), axis=0, return_inverse=True)
    group = same.ravel().copy()
    corner = group[tri]
    label = np.arange(group.max() + 1)
    while True:                                                 # the smallest number of an island spreads over it
        low = label[corner].min(axis=1)
        new = label.copy()
        np.minimum.at(new, corner.ravel(), np.repeat(low, 3))
        if (new == label).all():
            break
        label = new
    island = label[corner[:, 0]]
    middle = b.v[tri].mean(axis=1)
    for place in at:
        far = np.linalg.norm(middle - np.asarray(place), axis=1)
        mine = island == island[far.argmin()]
        good = far.min() < near and mine.sum() <= most
        if good:
            b.gone[left[mine]] = True
        print(f'DROP CLAY {place}: {int(mine.sum())} triangles, {1000. * far.min():.0f} mm away, {"gone" if good else "KEPT"}', flush=True)


def run_on(w, name, by=(.0, .02), rings=4, sides=8):
    """The ends of a cord run on along their own line, here behind the edges of the cloth it is tied to.

    A rope is always laid on the outermost cloth, so a way point past an edge would lift it onto the edge. by: metres its first and its
    last end get longer. rings: how many rings at each end share that.
    """
    piece = w.named(name)[0]
    line = piece.v[:-2].reshape(-1, sides, 3).mean(axis=1)
    share = np.arange(1, rings + 1)[:, None] / rings
    move = np.zeros_like(line)
    move[:rings] = share[::-1] * by[0] * g.unit(line[0] - line[2])
    move[-rings:] = share * by[1] * g.unit(line[-1] - line[-3])
    piece.v = piece.v + np.concatenate((np.repeat(move, sides, axis=0), move[:1], move[-1:]))
    line = line + move
    print(f'RUN ON {name}: its ends now at {np.round(line[0], 3).tolist()} and {np.round(line[-1], 3).tolist()}', flush=True)


def lay_cords(w, names, on, gap=.0012, bend=24., most=.03, sides=6):
    """Hanging ends of cords lie on the cloth below them, not in it, and fall in one line.

    The garments are changed after the cords were tied, so an end can run behind a hem that has moved, or keep the jog of an edge
    that is no longer there. Each end is one tube of rings with a point at either end. Seen from outside, its rings come to lie in
    front of the outermost cloth, and what hangs below an edge falls from it.

    on: garments it lies on. bend: from which bend in degrees on it is laid straight first. most: metres a ring may move.
    """
    b = w.body
    under = [w.named(n)[0] for n in on]
    count = np.cumsum([0] + [len(p.v) for p in under])
    faces = np.concatenate([_faces(p) + k for p, k in zip(under, count)])
    cloth = g.Skin(np.concatenate([p.v for p in under]), faces, np.concatenate([g.dense(p.w) for p in under]))
    middle = b.joint('pelvis')
    for name in names:
        for piece in w.named(name):
            ring = piece.v[:-2].reshape(-1, sides, 3)
            line = ring.mean(axis=1)
            size = np.linalg.norm(ring - line[:, None], axis=2).max()
            old, t = line.copy(), np.linspace(0., 1., len(line))
            way = g.unit(np.diff(line, axis=0))
            kink = np.degrees(np.arccos(np.clip(g.dot(way[1:], way[:-1]), -1., 1.))).max()
            if kink > bend:
                fit = np.stack((t, t * t), axis=1)
                line = line[:1] + fit @ (np.linalg.pinv(fit) @ (line - line[:1]))
            out = g.unit((line.mean(axis=0) - middle) * [1., 1., 0.])
            across = np.cross(out, (0., 0., 1.))
            need = np.zeros(len(line))
            for shift in (-1., 0., 1.):                          # both edges of the cord and its middle
                start = line + across * shift * size + out * .15
                hit = cloth.ray(start, np.repeat(-out[None], len(line), axis=0), .15 + most)[0]
                far = g.dot(hit - line, np.repeat(out[None], len(line), axis=0)) + size + gap
                need = np.maximum(need, np.where(np.isfinite(far) & (far < most), far, 0.))
            at = g.dot(line, np.repeat(out[None], len(line), axis=0))
            drop = np.linalg.norm(np.diff(line, axis=0), axis=1)
            goal = at + need
            for k in range(1, len(line)):                        # over an edge it falls straight, and above it leads there
                goal[k] = max(goal[k], goal[k - 1] - .25 * drop[k - 1])
            for k in range(len(line) - 2, 0, -1):
                goal[k] = max(goal[k], goal[k + 1] - .55 * drop[k])
            line = line + (goal - at)[:, None] * out
            move = line - old
            piece.v = piece.v + np.concatenate((np.repeat(move, sides, axis=0), move[:1], move[-1:]))
            if (goal - at).max() > .001:                         # what lies on cloth goes with it
                table, share = g.dense(piece.w), (.85 * g.step(0., .6, t))[:, None]
                own = g.lerp(table[:-2].reshape(len(line), sides, -1)[:, 0], cloth.weigh(line), share)
                piece.w = np.concatenate((np.repeat(own, sides, axis=0), own[:1], own[-1:]))
            print(f'LAY CORDS {name}: bend {kink:.0f} degrees, moved by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def _rows(table, p, k, turn):
    """The value of a table (direction, height) at every point's direction and its row k."""
    x = (turn(p) + np.pi) / (2. * np.pi) * 120.
    j, t = np.floor(x).astype(int) % 120, x % 1.
    return table[j, k] * (1. - t) + table[(j + 1) % 120, k] * t


def _faces(piece):
    f = piece.faces
    return np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]]))


shared = core.hook(16, 'costume')

# One step for several people: folds that start under the belt.
OWN = {'wind_round': wind_round, 'draw_in_cape': draw_in_cape, 'pulled_folds': shared.pulled_folds, 'tuck_top': shared.tuck_top, 'keep_under': shared.keep_under, 'seat_hem': seat_hem, 'lay_cords': lay_cords, 'drop_clay': drop_clay, 'unpinch_torn': unpinch_torn, 'lift_off': lift_off, 'run_on': run_on, 'torn_holes': torn_holes, 'inside_off': inside_off, 'rope_on': rope_on}
