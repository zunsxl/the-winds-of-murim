"""Steps for robes: hanging sleeves over sculpted ones, wrapped skirts, woven edges, and layers that open.

They run like every other row of "garments" in costume.json. A sculpt has one skin, so a robe with wide sleeves or an open
jacket first needs its old cloth folded in or drawn in.
"""
import numpy as np

import garment as g
import strip


def _along(b, side, p):
    """Metres along the arm from the shoulder joint over the elbow to the wrist, and the nearest place on it."""
    a, e, h = (b.joint(f'{n}_{side}') for n in ('upperarm', 'lowerarm', 'hand'))
    one, two = np.linalg.norm(e - a), np.linalg.norm(h - e)
    out = []
    for start, way, long, base, last in ((a, g.unit(e - a), one, 0., one), (e, g.unit(h - e), two, one, 9.)):
        s = np.clip((p - start) @ way, 0. if base else -9., last)
        q = start + s[:, None] * way
        out.append((np.linalg.norm(p - q, axis=1), base + s, q))
    near = out[0][0] <= out[1][0]
    return np.where(near, out[0][1], out[1][1]), np.where(near[:, None], out[0][2], out[1][2]), one, one + two


def tuck(w, radius):
    """Fold sculpted hanging sleeves in round the arm. radius: [metres along the arm, radius] rows.

    The lower corner of a wide sleeve's mouth hangs beyond the wrist, out of reach. It goes, with all that the folding tears.
    """
    b, rows = w.body, np.array(radius)
    v = b.v.copy()
    below, fingers = np.zeros(len(b.v), bool), b.share('thumb', 'index', 'middle', 'ring', 'pinky')
    for side, sign in (('l', 1.), ('r', -1.)):
        s, q, _, wrist = _along(b, side, b.v)
        d = b.v - q
        below |= (b.v[:, 0] * sign > 0.) & (b.arm > .28) & (s > wrist - .012) & (q[:, 2] - b.v[:, 2] > .075) & (fingers < .05)
        far = np.linalg.norm(d, axis=1)
        # Near the armpit the sheet moves half with the trunk. There its place tells it from the flank.
        aside = g.step(.150, .185, (b.v[:, 0] - w.spine(b.v[:, 2])[:, 0]) * sign) * g.step(.03, .12, b.arm)
        k = np.maximum(g.step(.22, .50, b.arm), aside) * (b.v[:, 0] * sign > 0.) * g.step(wrist + .012, wrist - .01, s)
        # The deeper a point hung, the closer it still lies to the outside, so the folds keep their order.
        size = np.interp(s, rows[:, 0], rows[:, 1])
        goal = np.where(far > size * .8, size * (.8 + .2 * (1. - np.exp(-(far - size * .8) / .1))), far)
        v += d * (k * (goal / np.maximum(far, 1e-9) - 1.))[:, None]
    ends = np.stack((b.tri, np.roll(b.tri, -1, 1)), axis=-1)
    longest = lambda p: np.linalg.norm(p[ends[..., 0]] - p[ends[..., 1]], axis=-1).max(axis=1)
    was, now = longest(b.v), longest(v)
    torn = (now > .03) & (now > 2.2 * was) | below[b.tri].any(axis=1)
    b.gone |= torn & ~b.face
    print(f'TUCK {torn.sum()} triangles of the old sleeves taken out', flush=True)
    b.reshape(v)


def forget(w, sole=.02):
    """Drop the loose rest of an old hem, and move all that is gone into the body, so that no later step measures it.

    What is left below the cut stands on the ground, or it belonged to the skirt. sole: how high a foot may begin.
    The points of an old skirt go inside the trunk, below its edge, and take the weights of the waist. Those of an old sleeve
    go to the middle of the arm with its weights. With their old weights a new garment would fly off with a leg or an arm.
    """
    b = w.body
    rest = b.tri[~b.gone]
    part = strip.islands(len(b.v), rest)
    floor, top = np.full(part.max() + 1, 9.), np.zeros(part.max() + 1)
    np.minimum.at(floor, part[rest], b.v[rest][..., 2])
    np.maximum.at(top, part[rest], b.v[rest][..., 2])
    b.gone |= ((floor > sole) & (top < w.landmarks()['knee']))[part[b.tri]].all(axis=1)
    kept = np.zeros(len(b.v), bool)
    kept[b.tri[~b.gone]] = True
    lost = ~kept & b.gone[b.tri].any() & np.isin(np.arange(len(b.v)), b.tri[b.gone])
    waist, low = w.landmarks()['waist'], kept & (b.arm < .04)
    edge, ring = b.v[low & (b.v[:, 2] > w.landmarks()['hip']), 2], low & (abs(b.v[:, 2] - waist) < .06)
    v, table = b.v.copy(), b.w.copy()
    v[lost] = w.spine(np.full(lost.sum(), edge.min() - .12 if len(edge) else waist))
    table[lost] = b.w[ring].mean(axis=0) if ring.any() else np.eye(len(b.names))[b.col['pelvis']]
    held = b.tree(~b.gone)
    for side, sign in (('l', 1.), ('r', -1.)):
        k = np.flatnonzero(lost & (b.arm > .1) & (b.v[:, 0] * sign > 0.))
        if len(k):
            v[k] = _along(b, side, b.v[k])[1]
            table[k] = held.weigh(v[k])
    b.w = table
    b.arm, b.leg = b.w @ b.reach, b.share('thigh', 'calf', 'foot', 'ball')
    b.reshape(v)


def clear_under(w, on, rim=.03, proud=.014):
    """Drop the sculpt under a fitted garment, also where its folds would come through. rim: what stays along the edges."""
    b, made = w.body, w.shells[on]
    co, _, _, d = made['skin'].nearest(b.v)
    under = (d < proud) & (d > -.09)
    edge = made['v'][np.concatenate(made['loops'])]
    far = np.array([np.linalg.norm(edge - q, axis=1).min() for q in co[under]])
    under[under] = far > rim
    b.gone |= under[b.tri].all(axis=1)


def _section(r, drop, count):
    """Outline of a sleeve across the arm: up the front, over the arm and down the back. The bottom is a fold."""
    y = np.r_[np.linspace(-drop, 0., 60)[:-1], np.linspace(0., r, 30)]
    x = np.where(y > 0., np.sqrt(np.maximum(r * r - y * y, 0.)),
                 r * g.lerp(1., np.clip(r / drop, .22, 1.), g.step(0., .8, -y / drop))
                 * np.sqrt(np.maximum(1. - (-y / drop) ** (2. if drop < 1.2 * r else 10.), 0.)))
    run = np.r_[0., np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    at = np.linspace(0., run[-1], count // 2 + 1)
    x, y = np.interp(at, run, x), np.interp(at, run, y)
    return np.r_[x, -x[-2:0:-1]], np.r_[y, y[-2:0:-1]]


def _hanging_weights(b, side, skin, line, p, s, start, elbow, seam_w):
    """Weights of a hanging sleeve: the arm along the top, the forearm for all that hangs from it.

    p: its points by station and column. s: metres of each station down the arm. start: where it is sewn on. elbow: where the elbow is.
    seam_w: the weights of the seam it is sewn to, or None.
    """
    stations, around = p.shape[:2]
    low = np.maximum((line[:, None] - p)[..., 2], 0.)
    top = skin.weigh(line + (0., 0., .03))
    top = g.soften(np.repeat(top[:, None], 3, axis=1), 6)[:, :1]
    hangs = np.zeros(len(b.names))
    hangs[b.col[f'lowerarm_{side}']] = 1.
    free = (g.step(.05, .20, low) * g.lerp(.75, 1., g.step(elbow - .06, elbow + .02, s))[:, None])[..., None]
    table = top * (1. - free) + hangs * free
    # Along the seam it moves exactly with the sleeve it is sewn to.
    sewn = g.step(start + .075, start + .035, s)[:, None, None]
    table = g.dense(g.lerp(table, skin.weigh(p.reshape(-1, 3)).reshape(table.shape), sewn).reshape(stations * around, -1))
    if seam_w is not None:
        table = table.reshape(stations, around, -1)
        table = g.dense(g.lerp(table, seam_w[None], g.step(.10, 0., s - start)[:, None, None]).reshape(stations * around, -1))
        # Its mouth hangs from the forearm. With the hand's own weights it would twist and tear when the wrist turns.
        held = [k for k, n in enumerate(b.names) if n.endswith(f'_{side}') and n.startswith(('hand', 'thumb', 'index', 'middle', 'ring', 'pinky'))]
        table[:, b.col[f'lowerarm_{side}']] += table[:, held].sum(axis=1)
        table[:, held] = 0.
    return table


def hanging_sleeve(w, name, side, colour, tile='Silk', lining='4A3833', facing='1E191B', trim='7C6132', start=.125,
                   drop=((0., 0.), (.03, 0.), (.07, .13), (.14, .33), (.21, .47), (.28, .53), (.36, .55)), room=.050, seed=41,
                   stations=33, around=68, folds=5, wave=.013, thick=.0030, inner='8A8270', pose='idle', frames=40, bend=1.1,
                   slant=0., on=None):
    """A wide sleeve that hangs from the forearm, with a facing and a narrow woven edge at its mouth.

    start: metres down the arm where it is sewn on. drop: [metres from there, how far it hangs below the arm]. It is
    draped in the pose and carried back with its own weights. What hangs follows the forearm and not its twist.
    slant: metres by which the lower corner of the mouth sits nearer to the elbow than its top at the wrist.
    Columns run round it from the fold at the bottom, up the front, over the arm and down the back.
    """
    b = w.body
    a, e, h = (b.joint(f'{n}_{side}') for n in ('upperarm', 'lowerarm', 'hand'))
    one, two = np.linalg.norm(e - a), np.linalg.norm(h - e)
    if on:
        seam, seam_w = _seam(w, on, side, around, thick)
        start = float(np.mean((seam - a) @ g.unit(e - a)))
    end = one + two + .012
    s = np.linspace(start, end, stations)
    past = h + g.unit(h - e) * .1
    line = np.stack([np.interp(s, (0., one, one + two + .1), (a[k], e[k], past[k])) for k in range(3)], axis=1)
    for _ in range(3):
        line[1:-1] = .25 * line[:-2] + .5 * line[1:-1] + .25 * line[2:]
    way = g.unit(np.gradient(line, axis=0) * [1., 1., 0.])
    up = np.array([0., 0., 1.])
    fore = np.cross(up, way)
    fore = np.where(fore[:, 1:2] > 0., -fore, fore)
    skin = b.outer(side)
    ring = w.limb('upperarm', 'lowerarm', side, max(start - .02, 0.), start + .02)
    fit = float(np.median(ring.r)) + .003
    p = np.empty((stations, around, 3))
    down = np.interp(s - start, *np.array(drop).T)
    for k in range(stations):
        r = g.lerp(fit, room, g.step(.10, .28, s[k] - start))
        x, y = _section(r, max(down[k], r), around)
        deep = g.step(.02, .30, -y)
        swing = wave * deep * np.sin(2. * np.pi * folds * (s[k] - start) / (end - start) + 1.3 * np.sin(3. * y) + seed)
        here, ahead = line[k], fore[k]
        if slant:
            at = s[k] - slant * g.step(0., max(down.max(), 1e-6), -y) * (s[k] - start) / (end - start)
            here = np.stack([np.interp(at, s, line[:, q]) for q in range(3)], axis=1)
            ahead = g.unit(np.stack([np.interp(at, s, fore[:, q]) for q in range(3)], axis=1))
        p[k] = here + ahead * (x + swing)[:, None] + up * y[:, None]
    if on:
        near = g.step(.09, 0., s - start)[:, None, None]
        p = p + near * (seam[None] + (line - line[0])[:, None] - p)
    table = _hanging_weights(b, side, skin, line, p, s, start, one, seam_w if on else None)
    # Drape it with the arms in the stance, round a closed form of the person.
    worn = b.outer()
    real = g.Skin(b.move(worn.v, worn.w, pose), worn.tri)
    body, tri = g.closing(real.v, worn.tri, .012, .002, .010)
    form = g.Skin(body, tri)
    q = b.move(p.reshape(-1, 3), table, pose).reshape(p.shape)

    def even(a, passes):
        for _ in range(passes):
            a = .5 * a + .25 * (np.roll(a, 1, 1) + np.roll(a, -1, 1))
            a[1:-1] = .25 * a[:-2] + .5 * a[1:-1] + .25 * a[2:]
        return a

    sewn_on = q.copy()
    # Whole folds move aside for the body, not single points, or the cloth would start crumpled.
    for _ in range(6):
        q = q + even(g.clear(q.reshape(-1, 3), form, .005, .09, 1).reshape(q.shape) - q, 4)
    # The first hand's breadth lies flat on the upper sleeve, where the two are sewn together.
    flat = g.step(start + .060, start + .030, s)[:, None, None]
    co, n, _, _ = real.nearest(q.reshape(-1, 3))
    if on:
        flat = g.step(.040, .004, s - start)[:, None, None]
        q = q + flat * (sewn_on - q)
    else:
        q = q + flat * (even((co + n * .0032).reshape(q.shape), 1) - q)
    pins = np.zeros((stations, around + 1))
    pins[s < start + (.012 if on else .036)] = 1.
    pins[:, np.abs(np.arange(around + 1) - around // 2) <= 2] = 1.
    q = _fall(np.concatenate((q, q[:, :1]), axis=1), pins, [(body, tri)], f'{w.p.i:02d}_sleeve_{side}', frames=frames,
                bend=bend, mass=.30, tension=26., self_gap=.004, friction=8., gap=.003)
    q[:, 0] = (q[:, 0] + q[:, -1]) / 2.
    q = q[:, :-1]
    if on:
        q = _calm_sleeve(q, sewn_on, s - start, form, even)
    else:
        q = q + (1. - flat) * (even(q.copy(), 3) - q)
    dye = g.paint(q, colour, seed, mottle=.06)
    under = g.paint(q, lining, seed + 1)
    piece = g.ring_sheet(name, tile, q, dye, thick, wear=.12, lining=under, hem=.0004)
    g.spread_ring(piece, table)
    # The weft runs along the arm, so the warp hangs.
    piece.uv = piece.uv[..., ::-1]
    made = [piece]
    run = g.lengths(q[:, around // 2])
    weights = table.reshape(stations, around, -1)
    for label, far, wide, lift, slot, dye_ in ((f'{name} facing', .0, .040, .0022, 'Silk', facing),
                                               (f'{name} gold edge', .004, .013, .0040, 'Brocade', trim)):
        at = np.interp(run[-1] - far - np.linspace(wide, 0., 4), run, np.arange(stations))
        made.append(_ring_band(label, slot, q, weights, at, thick * .5 + lift, dye_, seed))
    rest = lambda piece: b.unpose(piece.v, g.dense(piece.w), pose)
    for piece in made:
        piece.v = rest(piece)
    w.add(*made)
    # The arm inside is dressed in the narrow sleeve of the under robe. The old one goes.
    far, _, _, wrist = _along(b, side, b.v)
    old = (b.arm > .28) & (b.v[:, 0] * (1. if side == 'l' else -1.) > 0.) & (far > .045) & (far < wrist - .060)
    # So does what hung from it beside the hip.
    old |= (b.arm > .04) & (b.v[:, 0] * (1. if side == 'l' else -1.) > 0.) & (b.v[:, 2] < e[2] - .20)
    b.gone |= old[b.tri].all(axis=1)
    _under_sleeve(w, f'{name} under sleeve', side, inner, one + .105, one + two + .004, seed + 5)
    g.wear_layer(b, b.unpose(q.reshape(-1, 3), table, pose).reshape(q.shape), table, closed=True)


def _fall(p, pins, colliders, name, **k):
    """drape() for a closed sleeve. The seam of the ring lies on top of the arm, where it is pinned, not in the free fold below."""
    half = (p.shape[1] - 1) // 2
    turn = lambda q: np.concatenate((np.roll(q[:, :-1], half, 1), np.roll(q[:, :-1], half, 1)[:, :1]), axis=1)
    q = np.roll(g.drape(turn(p), turn(pins), colliders, name, **k)[:, :-1], -half, 1)
    return np.concatenate((q, q[:, :1]), axis=1)


def _seam(w, on, side, around, thick):
    """The sleeve edge of a shell as one ring of a hanging sleeve: from its lowest point up the front, over the arm and down the back."""
    from costume_shell import _arm
    made = w.shells[on]
    # Under the arm the edge of a short sleeve may run at a slant, because the flank belongs to it there.
    far = _arm(w, made['v'])[0] - made['ends'](made['v'])
    own = [q for q in made['loops'] if (made['v'][q, 0].mean() > 0.) == (side == 'l') and abs(np.median(far[q])) < .04]
    if not own:
        raise ValueError(f'"{on}" has no sleeve edge on side {side}: ' + ', '.join(f'{len(q)} points, {np.median(far[q]):.3f} m off' for q in made['loops']))
    q = min(own, key=lambda q: abs(np.median(far[q])))
    print(f'SEAM {on} {side}: {len(q)} points, {1000. * far[q].min():.0f} to {1000. * far[q].max():.0f} mm from the cut', flush=True)
    p, t = made['v'][q] - made['n'][q] * thick * .5, np.asarray(made['w'])[q]
    first = int(np.argmin(p[:, 2]))
    p, t = np.roll(p, -first, axis=0), np.roll(t, -first, axis=0)
    if p[1:len(p) // 2, 1].mean() > p[len(p) // 2:, 1].mean():          # -Y is the front
        p, t = np.r_[p[:1], p[:0:-1]], np.r_[t[:1], t[:0:-1]]
    p, t = np.r_[p, p[:1]], np.r_[t, t[:1]]
    run = g.lengths(p)
    at = np.arange(around) / around * run[-1]
    take = lambda a: np.stack([np.interp(at, run, a[:, k]) for k in range(a.shape[1])], axis=1)
    return take(p), g.dense(take(t))


def _calm_sleeve(q, sewn_on, far, form, even):
    """Take the crumples out of a draped sleeve near its seam and on top of the arm, and keep its front and back apart."""
    around = q.shape[1]
    top = g.step(16., 8., np.abs(np.arange(around) - around // 2))[None, :, None]
    near = g.step(.17, .09, far)[:, None, None]
    still = np.zeros(len(far), bool)
    still[:2] = True
    a = q.copy()
    for _ in range(26):
        a = even(a, 1)
        a[still] = sewn_on[still]
    q = q + np.maximum(near, .7 * top) * (a - q)
    q = q + .8 * (1. - near) * (even(q.copy(), 3) - q)
    half = around // 2
    front, back = np.arange(1, half), around - np.arange(1, half)
    room = .0075 * g.step(0., 5., np.minimum(front, half - front))[None]
    for _ in range(4):
        q[still] = sewn_on[still]
        way = g.unit(q[:, front].mean(axis=1) - q[:, back].mean(axis=1))[:, None]
        lack = np.maximum(room - g.dot(q[:, front] - q[:, back], np.broadcast_to(way, q[:, front].shape)), 0.)
        lack = np.where(lack < .06, lack, 0.)
        for _ in range(2):
            wide = np.pad(lack, 1, 'edge')
            lack = np.maximum(lack, .25 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]))
        q[:, front] += way * lack[..., None] * .5
        q[:, back] -= way * lack[..., None] * .5
        out = g.clear(q.reshape(-1, 3), form, .004, .05, 1).reshape(q.shape) - q
        q = q + even(out, 2)
    q[still] = sewn_on[still]
    return q


def _ring_band(label, tile, q, weights, at, lift, colour, seed):
    """A band round a closed grid between fractional rows."""
    rows, cols = q.shape[:2]
    wrap = np.concatenate((q[:, -1:], q, q[:, :1]), axis=1)
    n = g.normals(wrap)[:, 1:-1]
    n = n * (1. if np.mean(g.dot(n, q - q.mean(axis=1, keepdims=True))) > 0. else -1.)
    c = np.arange(cols)
    p = g.resample(q, at, c) + g.unit(g.resample(n, at, c)) * lift
    piece = g.ring_sheet(label, tile, p, g.paint(p, colour, seed, mottle=.05), .0012, inner=True, wear=.2, kind='trim')
    if tile == 'Brocade':
        piece.uv = piece.uv * 3.
    return g.spread_ring(piece, np.clip(g.resample(weights, at, c), 0., None))


def _under_sleeve(w, name, side, colour, low, high, seed):
    """The narrow sleeve of the robe below, softly wrinkled, down to the wrist."""
    b = w.body
    a, e, h = (b.joint(f'{n}_{side}') for n in ('upperarm', 'lowerarm', 'hand'))
    one, two = np.linalg.norm(e - a), np.linalg.norm(h - e)
    m, k = 26, 22
    s = np.linspace(low, high, m)
    line = np.stack([np.interp(s, (0., one, one + two), (a[j], e[j], h[j])) for j in range(3)], axis=1)
    way = g.unit(h - a)
    x = g.unit(np.cross(way, (0., 0., 1.)))
    y = np.cross(x, way)
    phi = np.linspace(0., 2. * np.pi, k, endpoint=False)
    crease = np.abs(np.sin(np.pi * (s[:, None] / .021 + .35 * np.sin(phi + seed) + .2 * np.sin(2. * phi)))) ** .6
    r = g.lerp(.029, .031, g.step(low, high, s))[:, None] + .0016 * crease
    p = line[:, None] + r[..., None] * (np.cos(phi)[None, :, None] * x + np.sin(phi)[None, :, None] * y)
    piece = g.ring_sheet(name, 'Linen', p, g.paint(p, colour, seed), .0024, wear=.2)
    t = g.soften(np.repeat(b.tree(b.sound()).weigh(line)[:, None], 3, axis=1), 2)[:, :1]
    w.add(g.spread_ring(piece, np.repeat(t, k, axis=1)))


def wrap_skirt(w, name, top, length, colour, tile='Silk', start=-32., lap=46., flare=.075, folds=(9, .020), gather=.004,
               over=.004, under=.010, rows=27, columns=104, low=0., sway=(.006, .014), seed=21, clear=.005, **look):
    """The skirt of an unbroken robe: one cloth that goes round the body and laps under its own front edge.

    start: where the outer edge lies, in degrees from the front, and lap: how far the cloth runs on below it. It follows
    the hips in a column and does not swing out as a hung panel would. folds: how many large folds run round the hem and
    their depth. gather: height of the small folds at the waist. low: metres below the waist where a skirt begins of which
    only the hem shows.
    """
    chart = w.trunk(top - .03, top + .03, rows=6, smooth=3)
    form = w.trunk(top - length - .05, top + .02, rows=36, smooth=2).skirt()
    deg = np.linspace(start, start + 360. + lap, columns)
    ang = np.radians(deg)
    ring = np.stack((np.cos(ang), np.sin(ang)), axis=1)
    a = np.linspace(low, length, rows)
    c = chart.middle(chart.at(top))
    r0 = chart.radius(ang, chart.at(top)) + over
    # The outer end rises over the inner one, which keeps its place on the layers below.
    outer = g.step(start + lap + 30., start + lap - 4., deg)
    phase = folds[0] * ang + 1.6 * g.noise(ring * 1.3, 1., seed + 2)
    big = np.abs(np.sin(phase / 2.)) ** .8 * (.70 + .45 * g.noise(ring * 1.7, 1., seed + 3))
    small = .5 + .5 * np.sin(3. * folds[0] * ang + 2. * g.noise(ring * 3., 1., seed + 4))
    p = np.empty((rows, columns, 3))
    for k, d in enumerate(a):
        t = d / length
        z = top - d * (1. + .008 * g.noise(ring * 2., 1., seed + 6) * t)
        near = form.radius(ang, form.at(z)) + clear if d > .02 else 0.
        r = np.maximum(r0 + d * flare * (.45 + .55 * t), near)
        for _ in range(6):
            r[1:-1] = .25 * r[:-2] + .5 * r[1:-1] + .25 * r[2:]
        r = r + folds[1] * t ** 1.1 * (big - .25) + gather * g.step(.0, .04, d) * g.step(.45, .10, t) * small + under * outer
        # The clearance comes last. A place that lacks it lifts its surroundings too, so no corner shows.
        for _ in range(3):
            lack = np.maximum(near + under * outer - r, 0.)
            for _ in range(3):
                lack = np.maximum(lack, np.convolve(np.pad(lack, 1, 'edge'), (.25, .5, .25), 'valid'))
            r = r + lack
        way = chart.direction(ang)
        p[k] = np.c_[c[:2] + way[:, :2] * r[:, None] + np.array(sway) * t ** 1.7, z]
    u = np.tile(g.lengths(np.swapaxes(p, 0, 1))[:, rows // 2], (rows, 1))
    return w.finish(name, tile, p, u, np.tile((a - low)[:, None], (1, columns)), colour, seed, **look)


def edge_band(w, name, on, side='left', wide=.036, start=0., colour='1E191B', tile='Silk', lift=.0016, thick=.0014,
              columns=4, seed=77, fine=1., trim=0.):
    """A band of other cloth sewn along the left or right edge of a finished panel.

    start: metres in from that edge. fine: how much smaller the woven figure is than on the bolt. trim: metres left bare
    at its beginning.
    """
    made = w.named(on)[0]
    rows, cols, _ = made.notes['grid']
    p, face = made.near[:rows * cols].reshape(rows, cols, 3), made.v[:rows * cols].reshape(rows, cols, 3)
    table = made.w[:rows * cols].reshape(rows, cols, -1)
    run = g.lengths(np.swapaxes(p, 0, 1)).mean(axis=1)
    at = np.linspace(start, start + wide, columns)
    at = np.interp(at if side == 'left' else run[-1] - at[::-1], run, np.arange(cols))
    r = np.flatnonzero(g.lengths(p[:, 0]) >= trim)
    out = g.unit(face - p)
    q = g.resample(face, r, at) + g.unit(g.resample(out, r, at)) * (lift + thick * .5)
    u, v = np.tile(np.linspace(0., wide, columns), (len(r), 1)), np.tile(g.lengths(q[:, 0])[:, None], (1, columns))
    piece = g.sheet(name, tile, q, u, v, g.paint(q, colour, seed, mottle=.05), thick, 0., wear=.2,
                    out=w.spine(q[..., 2].mean()), kind='trim', lined=False)
    piece.uv = piece.uv * fine
    w.add(g.spread(piece, np.clip(g.resample(table, r, at), 0., None)))


def aside(w):
    """Take off all that is worn so far. The pieces stay, but the next ones are fitted under them."""
    w.off = w.body.layers[:]
    del w.body.layers[:]


def back_on(w):
    w.body.layers += w.off


def draw_in(w, low, high, side, front, back, soft=.05):
    """Pull the sculpted jacket in to an oval waist between two heights. side, front and back: its half widths."""
    b = w.body
    c = w.spine(b.v[:, 2])
    d = b.v - c
    far = np.linalg.norm(d[:, :2], axis=1)
    x, y = d[:, 0] / np.maximum(far, 1e-9), d[:, 1] / np.maximum(far, 1e-9)
    oval = 1. / np.sqrt((x / side) ** 2 + (y / np.where(y < 0., front, back)) ** 2)
    k = g.step(low, low + soft, b.v[:, 2]) * g.step(high, high - soft, b.v[:, 2]) * g.step(.56, .37, b.arm)
    v = b.v.copy()
    v[:, :2] = c[:, :2] + d[:, :2] * (1. - k * np.clip(1. - oval / np.maximum(far, 1e-9), 0., 1.))[:, None]
    b.reshape(v)


def square_ends(w, name, end, low, over=.05):
    """Draw both lower ends of a front facing down to the hem. end: where they stop now."""
    for piece in w.named(name):
        z = piece.v[:, 2]
        k = np.clip((end + over - z) / over, 0., 1.5)
        piece.v[:, 2] = z - k * (end - low)
