"""Dressing steps for what holds clothes and loads: straps, sashes, belts, cords, rings, knots and tassels.

Every strap ends on something. Its path is pulled tight over all that is worn
so far, and its weights come from what lies under it, so it follows the body.
"""
import numpy as np

import garment as g


def _facing(skin, path, passes=5):
    """Smoothed surface normals along a path."""
    n = skin.nearest(path)[1]
    for _ in range(passes):
        n[1:-1] = .25 * n[:-2] + .5 * n[1:-1] + .25 * n[2:]
    return g.unit(n)


def _trail(w, passes=6):
    for _ in range(passes):
        w[1:-1] = .25 * w[:-2] + .5 * w[1:-1] + .25 * w[2:]
    return w


def strap(w, name, points, wide=.03, thick=.004, colour='35291F', tile='Leather', gap=.003, zone='trunk', hold=True,
          fold=(0., 0.), seed=3, calm=.5, columns=4, spacing=.020, bulge=0., wear=.45, tight=False, pins=0, pin_colour='6F5A38', over=()):
    """A flat strap over the clothes. A way point ["ring", name] ends it on a ring.

    fold: length turned back over each end, where it goes round a ring. pins: bronze
    studs that fasten each end that is not on a ring. over: as for rope(), pieces that it lies on top of.
    """
    b = w.body
    skin = b.outer(zone)
    rings = getattr(w, 'rings', {})
    spots = [rings[q[1]][0] if q[0] == 'ring' else w.spot(q) for q in points]
    for end, inner in ((0, 1), (-1, -2)):
        if points[end][0] == 'ring':
            # The hide turns round the bar, so the strap stops at the ring and not in its middle.
            c, r = rings[points[end][1]][0], rings[points[end][1]][4]
            spots[end] = c + g.unit(spots[inner] - c) * (r + thick * .6)
    path = g.taut(spots, skin, gap + thick / 2., spacing, hold=hold)
    tops = [_worn(w, k) for k in over]
    if tops:
        path = _on_top(b, path, tops, skin, gap + thick / 2.)
    # The same smoothing in metres, whatever the spacing. Otherwise a finely cut strap gets a ragged edge.
    even = max(1, round((.020 / spacing) ** 2))
    n = _facing(skin, path, 5 * even)
    t = g.unit(np.gradient(path, axis=0))
    side = _trail(g.unit(np.cross(t, n)), 2 * even)
    x = np.linspace(-.5, .5, columns)
    p = path[:, None] + side[:, None] * (x * wide)[None, :, None]
    p = g.clear(p.reshape(-1, 3), skin, gap + thick / 2., .05, 2).reshape(p.shape)
    # Hide keeps its own stiffness across the width.
    line = p.mean(axis=1, keepdims=True)
    p = .5 * p + .5 * (line + side[:, None] * (x * wide)[None, :, None])
    for _ in range(3):
        p = g.clear(_trail(p, 2 * even).reshape(-1, 3), skin, gap * .5 + thick / 2., .05, 1).reshape(p.shape)
    p = _trail(p, 1)
    p += n[:, None] * (bulge * (1. - 4. * x ** 2))[None, :, None]
    u, v = np.tile(x * wide + wide / 2., (len(path), 1)), np.tile(g.lengths(path)[:, None], (1, columns))
    table = _trail(_follow(w.skin_weights(path, zone, calm), path, tops, gap + thick / 2.), 6 * even)
    grid = np.repeat(table[:, None], columns, axis=1)
    away = w.spine(path[:, 2].mean())
    piece = g.sheet(name, tile, p, u, v, g.paint(p, colour, seed), thick, wear=wear, out=away, kind='strap')
    w.add(g.spread(piece, grid))
    for end, long in zip((0, -1), fold):
        if not long:
            continue
        m = max(int(round(long / spacing)), 2) + 1
        pick = np.arange(m) if end == 0 else np.arange(len(path) - m, len(path))
        q = p[pick] + n[pick][:, None] * (thick * 1.05)
        piece = g.sheet(f'{name} turned end', tile, q, u[pick], v[pick], g.paint(q, colour, seed + 1), thick, wear=wear,
                        out=away, kind='strap')
        w.add(g.spread(piece, grid[pick]))
    for end, (k, step_in) in enumerate(((0, 1), (-1, -1))):
        if pins and points[k][0] != 'ring':
            c = path[k] + g.unit(path[k + step_in] - path[k]) * wide * .38 + n[k] * thick * .5
            for x in np.linspace(-.27, .27, pins) if pins > 1 else (0.,):
                _dome(w, f'{name} pin', c + side[k] * x * wide, n[k], .0052, .0034, pin_colour, seed + end)
    w.paths = getattr(w, 'paths', {})
    w.paths[name] = path, n, table, wide, thick
    g.wear_layer(b, p + n[:, None] * thick, grid, tight)


def _band(w, z, wide, columns, rows, swell, tilt=0., slope=.25, cinch=True):
    """A closed grid round the waist. Returns the grid, turn angles and heights."""
    # Bands sit at the waist and do not follow the skirts out below them.
    low, high = z - wide * .5 - abs(tilt), z + wide * .5 + abs(tilt)
    chart = w.trunk(low - .02, high + .02, rows=16, smooth=3, swell=swell)
    if cinch:
        top = chart.r[chart.t > .55].mean(axis=0)
        chart.r = np.clip(chart.r, top - .15 * wide, top + slope * wide * np.clip(1. - chart.t, 0., 1.)[:, None])
    chart.r = g.Chart.blur(chart.r, 3)
    # The cloth starts and ends at the wearer's left side, where an arm covers the seam.
    turn = np.linspace(-np.pi, np.pi, columns, endpoint=False) - np.radians(80.)
    y = np.linspace(.5, -.5, rows)
    return chart, np.tile(turn, (rows, 1)), z + y[:, None] * wide + tilt * np.cos(turn)[None], y


def sash(w, name, z, wide=.08, colour='4E2529', tile='Hemp', folds=3.2, depth=.0055, thick=.006, drift=1.4, seed=5,
         columns=72, rows=17, tilt=0., swell=5, fade=None, tight=True, dirt=None, hold=.0035):
    """Cloth wound round the waist, gathered in soft creases that wander along it.

    hold: how far it stands off the skirts and folds that it holds, or 0 where a belt covers its lower edge.
    """
    b = w.body
    chart, turn, high, y = _band(w, z, wide, columns, rows, swell, tilt)
    ring = np.stack((np.cos(turn), np.sin(turn)), axis=-1) * 1.6
    wander = g.fbm(np.concatenate((ring, np.repeat(y[:, None, None], columns, axis=1) * .4), axis=-1), .8, seed, 2)
    phase = folds * (y[:, None] + .5) + drift * np.sin(turn + seed) * .5 + .9 * wander
    crease = np.abs(np.sin(np.pi * phase)) ** .55
    edge = 1. - np.abs(2. * y[:, None]) ** 6
    off = edge * (thick + depth * crease) - .002
    p = chart.point(turn, chart.at(high), off)
    # It presses on the folds it holds and swells softly over the rest. Nothing below comes through.
    skin = b.outer('trunk')
    for _ in range(6 if hold else 0):
        d = g.clear(p.reshape(-1, 3), skin, hold, .03, 1).reshape(p.shape) - p
        for _ in range(2):
            d = .5 * d + .25 * (np.roll(d, 1, 1) + np.roll(d, -1, 1))
            q = np.pad(d, ((1, 1), (0, 0), (0, 0)), 'edge')
            d = .5 * d + .25 * (q[:-2] + q[2:])
        p = p + d
    dye = g.paint(p, colour, seed, fade=fade, fade_at=np.ravel(.5 * crease), dirt=dirt, dirt_at=np.ravel(.5 * (1. - crease)))
    dye[:, :3] *= (.62 + .38 * crease.ravel())[:, None]
    piece = g.ring_sheet(name, tile, p, dye, inner=False, wear=.25)
    # The weft runs round the body.
    piece.uv = piece.uv[..., ::-1]
    t = g.soften(w.skin_weights(p, 'trunk', 1.), 5)
    # The lower edge holds the skirt and moves with it, the upper edge with the jacket.
    if hold and z < w.landmarks()['waist'] + .10:
        t = g.lerp(w.leg_weights(p).reshape(t.shape), t, g.step(-.35, .5, y)[:, None, None])
    w.add(g.spread_ring(piece, t))
    g.wear_layer(b, p, t, tight, closed=True)


def belt(w, name, z, wide=.042, thick=.005, colour='35291F', tile='Leather', seed=6, columns=64, tilt=0., swell=4,
         studs=0, stud_colour='6F5A38', gap=(0., 0.), tight=True, edge='241C16', slope=.25):
    """A plain hide belt. studs: how many small bronze domes, left out between the two gap angles. slope: how far it may lean
    out with cloth that flares over the hips below it. A drawn in belt would sink into that cloth with its lower edge."""
    b = w.body
    profile = np.array([(.5, -.002), (.5, .55 * thick), (.44, thick), (.15, thick * 1.12), (-.15, thick * 1.12),
                        (-.44, thick), (-.5, .55 * thick), (-.5, -.002)])
    chart, turn, _, _ = _band(w, z, wide, columns, len(profile), swell, tilt, slope)
    high = z + profile[:, :1] * wide + tilt * np.cos(turn)
    p = chart.point(turn, chart.at(high), profile[:, 1:])
    dye = g.paint(p, colour, seed, dirt=edge, dirt_at=np.ravel(np.repeat(.8 * (abs(profile[:, :1]) > .4), columns, axis=1)))
    piece = g.ring_sheet(name, tile, p, dye, inner=False, wear=.45, kind='strap')
    piece.uv = piece.uv[..., ::-1]
    t = g.soften(w.skin_weights(p, 'trunk', 1.), 5)
    w.add(g.spread_ring(piece, t))
    g.wear_layer(b, p, t, tight, closed=True)
    if studs:
        a = np.linspace(-180., 180., studs, endpoint=False) + 180. / studs
        for k in a:
            if gap[0] < k < gap[1]:
                continue
            at = chart.point(np.radians(k), chart.at(z + tilt * np.cos(np.radians(k))), thick * 1.1)
            n = chart.direction(np.radians(k))
            _dome(w, f'{name} stud', at, n, .0052, .003, stud_colour, seed)


def _dome(w, name, at, n, wide, high, colour, seed=0, sides=8, tile='Bronze'):
    a = g.unit(np.cross(n, (0., 0., 1.)))
    c = np.cross(n, a)
    phi = np.linspace(0., 2 * np.pi, sides, endpoint=False)
    rings = [at + (np.cos(phi)[:, None] * a + np.sin(phi)[:, None] * c) * wide * r + n * high * h
             for r, h in ((1., -.3), (1., .25), (.62, .8))]
    v = np.concatenate((*rings, [at + n * high]))
    f = np.concatenate((g.grid_faces(3, sides, closed=True),
                        np.stack((2 * sides + np.arange(sides), 2 * sides + (np.arange(sides) + 1) % sides,
                                  np.full(sides, 3 * sides), np.full(sides, -1)), axis=1)))
    q = v[f[0]]
    if g.dot(np.cross(q[1] - q[0], q[3] - q[0]), q.mean(axis=0) - at) < 0.:
        f = np.where(f[:, 3:] < 0, f[:, [1, 0, 2, 3]], f[:, [3, 2, 1, 0]])
    uv = np.stack(((v - at) @ a, (v - at) @ c), axis=1)
    piece = g.Piece(name, tile, v, f, uv[np.where(f < 0, 0, f)], g.paint(v, colour, seed, wear=.5), kind='small')
    w.add(g.rigid(piece, w.skin_weights(np.reshape(at, (1, 3)), 'trunk', 1.)))


def ring(w, name, at=None, on=None, end=0, radius=.017, bar=.0032, colour='7A6238', tile='Bronze', lift=.004, seed=8,
         tie=None, push=0.):
    """A cast ring on the clothes, or at the end of a strap. tie adds a thong that lashes the end to it."""
    b = w.body
    if on:
        path, normal, table, wide, thick = w.paths[on]
        way = g.unit(path[end] - path[1 if end == 0 else -2])
        c, n, t = path[end] + way * (radius * .55 + push), normal[end], table[end]
    else:
        c = w.spot(at)
        n = b.outer('trunk').nearest(c[None])[1][0]
        way = np.array([0., 0., -1.])
        t = w.skin_weights(c[None], 'trunk', .5)[0]
    c = c + n * lift
    a = g.unit(way - n * g.dot(way, n))
    s = np.cross(n, a)
    phi = np.linspace(0., 2 * np.pi, 18, endpoint=False)
    path = c + radius * (np.cos(phi)[:, None] * a + np.sin(phi)[:, None] * s)
    piece = g.tube(name, tile, path, bar, colour, 7, closed=True, seed=seed, wear=.6, kind='small')
    w.add(g.rigid(piece, t))
    w.rings = getattr(w, 'rings', {})
    w.rings[name] = c, n, a, t, radius
    if tie:
        thong(w, name + ' thong', c + a * radius * .1, n, a, t, colour=tie, seed=seed)


def _trefoil(size, flat=.6, count=26):
    t = np.linspace(0., 2 * np.pi, count, endpoint=False)
    p = np.stack((np.sin(t) + 2. * np.sin(2 * t), np.cos(t) - 2. * np.cos(2 * t), -np.sin(3 * t) * 1.5), axis=1) / 3.
    return p * [size, size, size * flat]


def thong(w, name, at, n, way, table, colour='4F1F22', radius=.0022, size=.009, ends=(.07, .055), seed=4, tile='Leather'):
    """A knotted hide lace with two hanging ends."""
    s = np.cross(n, way)
    frame = np.stack((s, way, n))
    knot = g.tube(name, tile, _trefoil(size, .55) @ frame + at + n * size * .5, radius * 1.15, colour, 5, closed=True,
                  seed=seed, kind='cord')
    w.add(g.rigid(knot, table))
    for k, long in enumerate(ends):
        if long:
            _hang(w, f'{name} end', at + s * (.004 - .008 * k) + n * size * .6, long, radius, colour, tile, seed + k,
                  s * (.25 - .5 * k), table)


def _hang(w, name, at, long, radius, colour, tile, seed, sway=0., table=None, sides=6, spacing=.014, weigh=None,
          zone='all', follow=.6):
    """A loose cord that falls along the clothes. Returns its end and the way it points."""
    b = w.body
    skin = b.outer(zone)
    n = max(int(round(long / spacing)), 3)
    path = [np.array(at, 'd')]
    d = g.unit(np.array([0., 0., -1.]) + sway)
    for k in range(n):
        d = g.unit(d * .7 + np.array([0., 0., -.3]))
        q = path[-1] + d * long / n
        q = g.clear(q[None], skin, radius + .0015, .05, 1)[0]
        path.append(q)
    path = np.array(path)
    for _ in range(3):
        path[1:-1] = .25 * path[:-2] + .5 * path[1:-1] + .25 * path[2:]
    # Smoothing pulls it into whatever it crosses, such as the edge of a belt.
    path[1:] = g.clear(path[1:], skin, radius + .0015, .05, 2)
    piece = g.tube(name, tile, path, radius, colour, sides, seed=seed, kind='cord')
    under = w.leg_weights(path) if weigh is None else weigh(path)
    if table is not None:
        k = g.step(0., long * .8, g.lengths(path))[:, None] * follow
        under = g.lerp(np.repeat(np.asarray(table)[None], len(path), axis=0), w.skin_weights(path, zone), k)
    piece.w = np.concatenate((np.repeat(under, sides, axis=0), under[:1], under[-1:]))
    w.add(piece)
    return path[-1], g.unit(path[-1] - path[-2]), under[-1]


def tassel(w, name, at, way, table, long=.075, wide=.010, colour='4F1F22', seed=4, strands=9):
    """Bound threads: a head, a neck and a fluted skirt with uneven ends."""
    way = g.unit(np.asarray(way, 'd'))
    a = g.unit(np.cross(way, (0., 1., 0.1)))
    c = np.cross(way, a)
    sides = strands * 2
    phi = np.linspace(0., 2 * np.pi, sides, endpoint=False)
    flute = np.where(np.arange(sides) % 2 == 0, 1., .62)
    rng = np.random.default_rng(seed)
    rows = [(.25, .0, 0.), (.72, .035, 0.), (.78, .12, .1), (.45, .17, 0.), (.48, .20, 0.), (.80, .30, .7), (1., .62, 1.),
            (1.08, 1., 1.)]
    v = []
    for r, t, f in rows:
        k = 1. - f * (1. - flute)
        down = long * t * (1. + (.10 * rng.normal(size=sides) if t == 1. else 0.))
        v.append(at + (way[None] * np.reshape(down, (-1, 1))
                       + (np.cos(phi)[:, None] * a + np.sin(phi)[:, None] * c) * (wide * r * k)[:, None]))
    v = np.concatenate((*v, [at + way * long * .8]))
    f = g.grid_faces(len(rows), sides, closed=True)
    last = (len(rows) - 1) * sides
    end = np.stack((last + np.arange(sides), last + (np.arange(sides) + 1) % sides, np.full(sides, len(v) - 1),
                    np.full(sides, -1)), axis=1)
    f = np.concatenate((f, end))
    q = v[f[sides * 2]]
    if g.dot(np.cross(q[1] - q[0], q[3] - q[0]), q.mean(axis=0) - at - way * long * .1) < 0.:
        f = np.where(f[:, 3:] < 0, f[:, [1, 0, 2, 3]], f[:, [3, 2, 1, 0]])
    U = np.r_[np.tile(phi * wide, len(rows)), 0.]
    V = np.r_[np.repeat([t * long for _, t, _ in rows], sides), long]
    uv = np.stack((U, V), axis=1)
    dye = g.paint(v, colour, seed, mottle=.14)
    dye[:-1, :3] *= np.where(np.tile(np.arange(sides) % 2 == 0, len(rows)), 1.12, .55)[:, None]
    piece = g.Piece(name, 'Rope', v, f, uv[np.where(f < 0, 0, f)], dye, kind='tassel')
    w.add(g.rigid(piece, table))


def cord(w, name, z=None, points=None, radius=.0036, colour='4F1F22', turns=1, at=20., tails=(.26, .20), tassels=.07,
         tile='Rope', seed=9, gap=.0015, knot=.013, tilt=0., spread=.010):
    """A twisted cord round the waist, knotted at an angle, with two tasselled ends."""
    b = w.body
    chart, *_ = _band(w, z, turns * radius * 2.2, 8, 3, 6, tilt, cinch=False)
    # One loop per turn, each beside the last, so that nothing has to cross.
    for k in range(turns):
        turn = np.linspace(-np.pi, np.pi, 56, endpoint=False)
        off = (k - (turns - 1) / 2.) * radius * 2.1
        path = chart.point(turn, chart.at(z + off + tilt * np.cos(turn)), radius + gap)
        piece = g.tube(name, tile, path, radius, colour, 6, closed=True, seed=seed + k, kind='cord')
        t = w.skin_weights(path, 'trunk', 1.)
        t = (t + np.roll(t, 1, 0) + np.roll(t, -1, 0)) / 3.
        piece.w = np.repeat(t, 6, axis=0)
        w.add(piece)
    a = np.radians(at)
    c, n = chart.point(a, chart.at(z + tilt * np.cos(a)), radius * 1.6), chart.direction(a)
    s = np.cross(np.array([0., 0., 1.]), n)
    t = w.skin_weights(c[None], 'trunk', 1.)[0]
    frame = np.stack((s, np.array([0., 0., 1.]), n))
    lump = g.tube(name + ' knot', tile, _trefoil(knot, .5) @ frame + c + n * knot * .35, radius * 1.05, colour, 6, closed=True, seed=seed, kind='cord')
    w.add(g.rigid(lump, t))
    for k, long in enumerate(tails):
        start = c + s * spread * (.5 - k) + n * knot * .5 - np.array([0., 0., knot * .6])
        end, way, table = _hang(w, f'{name} tail', start, long, radius, colour, tile, seed + k, s * (.12 - .24 * k), zone='trunk')
        if tassels:
            tassel(w, f'{name} tassel', end, way, table, tassels, colour=colour, seed=seed + k)


def reseat(w, group, down=0., gap=.004, inward=0.):
    """Move an old belt prop straight out until it lies on the new clothes. group: a slot such as belt_r."""
    import core
    import strip
    b, gear = w.body, w.ctx.gear
    pick = strip.pick(w.ctx, [group if '/' in group else group + '/*'])
    if not pick.any():
        raise ValueError(f'{w.p.i:02d} has no equipment in {group}')
    v = core.vertices(gear)
    q = v[pick] - [0., 0., down]
    middle = q.mean(axis=0) - w.spine(q[:, 2].mean())
    way = g.unit(middle * [1., 1., 0.])
    hit, _ = b.outer('trunk').ray(q + way * .4, np.repeat(-way[None], len(q), axis=0), .8)
    need = g.dot(hit - q, np.repeat(way[None], len(q), axis=0))
    push = np.nanmax(need) + gap - inward if np.isfinite(need).any() else 0.
    v[pick] = q + way * push
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'RESEAT {group} moved out {push * 1000:.0f} mm', flush=True)


def hook_on(w, group, on, turn=0., press=.003):
    """Lay the tongue of a belt prop flat on a belt or sash, its turned end over the upper edge. group: a slot such as belt_r.

    on: the belt or sash whose edge it grips. turn: degrees round the body. The tongue leans as the clothes behind it do, and
    presses its back into their highest folds, which its thickness hides. What hangs from its ring goes along, and swings out until it lies on the clothes.
    """
    import core
    import strip
    b, gear = w.body, w.ctx.gear
    pick = lambda *names: strip.pick(w.ctx, [f'{group}/{n}' for n in names])
    v = core.vertices(gear)
    moved, said = _hook(w, v, pick('Belt tongue', 'Belt keeper'), pick('Turned leather'), pick('Hanger', 'Sling ring'),
                        pick('Keeper', 'Tongue return', 'Turned tab', 'Ring lashing'), pick('Peened stud'), pick('*'), on, turn, press)
    gear.data.vertices.foreach_set('co', moved.astype('f').ravel())
    gear.data.update()
    print(f'HOOK {group} on {on}: {said}', flush=True)


def _hook(w, v, tongue, turned, ring, more, studs, every, on, turn, press):
    """The numbers of hook_on(): new points and a line for the log. The masks are over all points of the equipment."""
    b = w.body
    centre, eye = v[tongue].mean(axis=0), v[ring].mean(axis=0)
    # The tongue is long, wide and thin. Its ring hangs at the lower end, on the side that is seen.
    thin, _, up = np.linalg.eigh(np.cov((v[tongue] - centre).T))[1].T
    up = up * np.sign((centre - eye) @ up)
    into = thin * np.sign((centre - eye) @ thin)
    stay = tongue | turned | ring | more
    frame = np.stack((up, into, np.cross(up, into)), axis=1)
    box = v[tongue] @ frame
    stay |= studs & ((v @ frame > box.min(axis=0) - .008) & (v @ frame < box.max(axis=0) + .008)).all(axis=1)      # its own rivet
    way = g.unit((centre - w.spine(centre[2:3])[0]) * [1., 1., 0.])
    a = np.radians(turn)
    way = np.array([way[0] * np.cos(a) - way[1] * np.sin(a), way[0] * np.sin(a) + way[1] * np.cos(a), 0.])
    side = np.cross((0., 0., 1.), way)
    belt = w.named(on)[0].v
    axis = w.spine(belt[:, 2])
    here = (np.abs((belt - axis) @ side) < .014) & ((belt - axis) @ way > 0.)
    edge = belt[here, 2].max()
    foot = w.spine(np.array([edge]))[0]

    def face(high, wide):
        """How far the clothes reach out along `way` at some heights and places beside the middle."""
        at = foot + way * .4 + side * np.ravel(wide)[:, None]
        at[:, 2] = np.ravel(high)
        hit, _ = b.outer('trunk').ray(at, np.repeat(-way[None], len(at), axis=0), .6)
        return ((hit - foot) @ way).reshape(np.shape(high))

    high, wide = np.meshgrid(np.linspace(edge - .004, edge - np.ptp(v[tongue] @ up) + .006, 25), np.linspace(-.011, .011, 5), indexing='ij')
    z, r = high[:, 0], np.nanmax(face(high, wide), axis=1)
    best = None
    for i in range(len(z)):
        for slope in (*((r[i] - r[:i]) / (z[i] - z[:i])), -.55, .35):
            line = r[i] + slope * (z - z[i])
            if -.5501 < slope < .3501 and (line - r).min() > -2e-5 and (best is None or (line - r).mean() < best[0]):
                best = (line - r).mean(), slope, r[i] - slope * z[i]
    _, slope, base = best
    new_up, new_into = g.unit(way * slope + (0., 0., 1.)), -g.unit(way - np.array([0., 0., slope]))
    old = np.stack((up, into, np.cross(up, into)))
    turned_to = np.stack((new_up, new_into, np.cross(new_up, new_into)))
    rotate = old.T @ turned_to
    under = (v[turned] @ up).min() if turned.any() else (v[tongue] @ up).max()
    start = up * under + into * (v[tongue] @ into).max() + old[2] * (centre @ old[2])
    top = edge + .001
    goal = foot + way * (base + slope * top) + new_into * press
    goal[2] = top
    out = v.copy()
    out[stay] = goal + (v[stay] - start) @ rotate
    rest = every & ~stay
    swing = 0.
    if rest.any():
        pivot = goal + (eye - start) @ rotate
        hang = v[rest] - eye
        low, broad = hang[:, 2].min(), np.abs(hang @ side).max()
        zs, xs = np.linspace(pivot[2] + .02, pivot[2] + low - .03, 22), np.linspace(-broad, broad, 5)
        reach = np.nanmax(np.nan_to_num(face(*np.meshgrid(zs, xs, indexing='ij')), nan=-1.), axis=1)
        loose = hang[:, 2] < -.025              # the threads at the ring touch the clothes anyway
        tries = []
        for t in np.radians(np.arange(-20., 41., 1.)):
            q = pivot + hang + way * ((hang @ way) * (np.cos(t) - 1.) - hang[:, 2] * np.sin(t))[:, None]
            q[:, 2] += hang[:, 2] * (np.cos(t) - 1.) + (hang @ way) * np.sin(t)
            sunk = max(.001 - ((q - foot) @ way - np.interp(q[:, 2], zs[::-1], reach[::-1]))[loose].min(), 0.)
            tries.append((round(sunk, 4), abs(t), t, q))
        sunk, _, swing, out[rest] = min(tries, key=lambda k: k[:2])
    free = 1000. * (base + slope * z - r - press)
    return out, (f'edge at {edge:.3f}, {np.median(free):.1f} mm off the clothes ({free.min():.0f} to {free.max():.0f}), leans {np.degrees(np.arctan(slope)):.0f} degrees, '
                 f'moved {1000. * np.linalg.norm(goal - start):.0f} mm, the rest swings out {np.degrees(swing):.0f} degrees')


def _anchor(w, row):
    """["prop", name, [x, y, z]]: a point in the box round a prop, from -1 to 1 on every side, and the prop's joints."""
    import core
    import strip
    pick = strip.pick(w.ctx, [row[1]])
    if not pick.any():
        raise ValueError(f'{w.p.i:02d} has no prop {row[1]}')
    v = core.vertices(w.ctx.gear)[pick]
    low, high = v.min(axis=0), v.max(axis=0)
    at = (low + high) / 2. + np.asarray(row[2] if len(row) > 2 else (0., 0., 0.)) * (high - low) / 2.
    near = v[np.argmin(np.linalg.norm(v - at, axis=1))]
    return near, g.weights_of(w.ctx.gear, w.body.names)[pick].mean(axis=0)


def _worn(w, name):
    """The outer side of a finished panel, with its weights."""
    from costume_shell import _cover
    made = _cover(w, name)
    return g.Skin(made['v'], made['tri'], g.dense(w.named(name)[0].w)[:len(made['v'])])


def _follow(table, path, tops, gap):
    """Where a line touches one of these pieces it takes the weights of that place, so that both move as one."""
    for top in tops:
        near = np.linalg.norm(top.nearest(path)[0] - path, axis=1) < gap + .006
        if near.any():
            table[near] = top.weigh(path[near])
    return table


def _on_top(b, path, tops, skin, gap):
    """Lift a line onto pieces that stand off the clothes. clear() alone leaves it caught between them and the body."""
    middle = b.joint('spine_05') - (0., 0., .06)
    here = np.zeros(len(path), bool)            # only the part on the pieces changes: a hand may hold the rope lower down
    for smooth in (3, 2, 1, 0):
        out = g.unit(path - middle)
        for top in tops:
            hit, _ = top.ray(path + out * .12, -out, .24)
            low = np.isfinite(hit).all(axis=1) & (g.dot(np.nan_to_num(hit) - path, out) > -gap)
            path = np.where(low[:, None], np.nan_to_num(hit) + out * gap, path)
            here |= low
        k = np.flatnonzero(np.convolve(here, np.ones(7), 'same') > 0.)
        k = k[(k > 0) & (k < len(path) - 1)]
        for _ in range(smooth):
            path[k] = .5 * path[k] + .25 * (path[k - 1] + path[k + 1])
        if smooth:
            path[k] = g.clear(path[k], skin, gap, .12, 1)
    return path


def rope(w, name, points, radius=.0065, colour='7A6A48', tile='Rope', gap=.0015, zone='all',
         turns=3, knot_at=None, knot=.016, tails=(.12, .09), seed=17, spacing=.018, calm=.6, over=()):
    """A twisted rope, or with a cloth tile a rolled cloth, that carries a load. Way points as for strap(), or ["prop", name, [x, y, z]].

    An end on a prop is wound round it with some turns and follows it. knot_at: a
    place along the rope, 0 to 1, that is tied with two loose tails. over: pieces that stand off the clothes, such as
    shoulder pads. The rope lies on top of them and moves with them.
    """
    b = w.body
    skin = b.outer(zone)
    ends = [_anchor(w, q) if q[0] == 'prop' else None for q in (points[0], points[-1])]
    spots = [_anchor(w, q)[0] if q[0] == 'prop' else w.spot(q) for q in points]
    path = g.taut(spots, skin, gap + radius, spacing)
    tops = [_worn(w, k) for k in over]
    if tops:
        path = _on_top(b, path, tops, skin, gap + radius)
    piece = g.tube(name, tile, path, radius, colour, 8, seed=seed, kind='cord')
    table = _trail(_follow(w.skin_weights(path, zone, calm), path, tops, gap + radius))
    run = g.lengths(path)
    for held, far in zip(ends, (run, run[-1] - run)):
        if held is not None:
            table = g.lerp(np.repeat(held[1][None], len(path), axis=0), table, g.step(.01, .10, far)[:, None])
    piece.w = np.concatenate((np.repeat(table, 8, axis=0), table[:1], table[-1:]))
    w.add(piece)
    for held, k, step_in in zip(ends, (0, -1), (1, -2)):
        if held is None or not turns:
            continue
        # A short coil round the rope itself, where the end is hitched to the prop.
        way = g.unit(path[step_in] - path[k])
        a = g.unit(np.cross(way, (0., 0., 1.) if abs(way[2]) < .9 else (0., 1., 0.)))
        c = np.cross(way, a)
        phi = np.linspace(0., 2 * np.pi * turns, 10 * turns + 1)
        coil = path[k] + way * (.004 + phi / (2 * np.pi) * radius * 1.5)[:, None] \
            + (np.cos(phi)[:, None] * a + np.sin(phi)[:, None] * c) * radius * 1.7
        hitch = g.tube(name + ' hitch', tile, coil, radius * .75, colour, 6, seed=seed + 1, kind='cord')
        w.add(g.rigid(hitch, held[1]))
    if knot_at is not None:
        k = int(round(knot_at * (len(path) - 1)))
        n = _facing(skin, path)[k]
        up = g.unit(np.array([0., 0., 1.]) - n * n[2])
        thong(w, name + ' knot', path[k] + n * radius * .8, n, up, table[k], colour, radius * .8, knot, tails, seed, tile)
    w.paths = getattr(w, 'paths', {})
    w.paths[name] = path, _facing(skin, path), table, radius * 2., radius * 2.


# Where the turns of a coil lie side by side, in rope widths: along the cloth and off it.
LAY = np.array([(-1., 0.), (0., .06), (1., 0.), (.5, .86), (-.5, .86), (0., 1.7), (1.6, .75)])


def coil(w, name, points, turns=5, radius=.009, colour='7A6A48', tile='Rope', gap=.004, span=.045, slack=.03, bones=(),
         cling=.0, press=None, bind=.22, bind_colour='5A4A31', seed=71, spacing=.022):
    """A coil of rope that hangs over a shoulder with the arm through it: one rope, laid round in turns.

    points: way points once round, from the top of the shoulder down the front and up the back. slack: how much lower the
    outer turns hang. bones: [bone, share at the top, share at the bottom] rows that carry it. cling: how far its upper
    part moves with what it lies on instead. press: name of a straw cape whose stalks it holds down. bind: where, 0 to 1 round the loop, a thin cord holds the turns together.
    """
    b = w.body
    worn = b.outer()
    skin = g.Skin(*g.closing(worn.v, worn.tri, span, .002, .010))
    spots = [w.spot(q, skin) for q in points]
    loop = g.taut([*spots, spots[0]], skin, gap + radius, spacing)[:-1]
    for _ in range(12):                                     # round the corner at the top, where it starts and ends
        loop = .5 * loop + .25 * (np.roll(loop, 1, 0) + np.roll(loop, -1, 0))
    way = g.unit(np.roll(loop, -1, 0) - np.roll(loop, 1, 0))
    out = skin.nearest(loop)[1]
    for _ in range(10):
        out = .5 * out + .25 * (np.roll(out, 1, 0) + np.roll(out, -1, 0))
    out = g.unit(out - way * g.dot(out, way)[:, None])
    side = np.cross(way, out)
    high = loop[:, 2]
    low = g.step(.55, 1., (high.max() - high) / np.ptp(high))
    count, n = len(loop), len(loop) * turns
    turn = np.arange(n + 1) / count
    k, t = np.arange(n + 1) % count, np.minimum(turn.astype(int), turns - 1)
    rng = np.random.default_rng(seed)
    # Each turn changes to the next place at the back, just before it reaches the shoulder again.
    change = g.step(.72, .97, turn - t)[:, None]
    lay = g.lerp(LAY[t], LAY[np.minimum(t + 1, turns - 1)], change) * 2.05 * radius
    drop = np.r_[0., rng.uniform(.3, 1., turns)] * slack
    fall = g.lerp(drop[t], drop[np.minimum(t + 1, turns)], change[:, 0]) * low[k]
    path = loop[k] + side[k] * (lay[:, :1] * (1. + .5 * low[k][:, None])) + out[k] * lay[:, 1:]
    path[:, 2] -= fall
    share = ((high - high.min()) / np.ptp(high))[k]
    table = np.zeros((n + 1, len(b.names)))
    for bone, top, bottom in bones:
        table[:, b.col[bone]] = g.lerp(bottom, top, share)
    table /= table.sum(axis=1, keepdims=True)
    if cling:
        under = np.asarray(w.skin_weights(loop, 'all'), 'd')
        for _ in range(8):
            under = .5 * under + .25 * (np.roll(under, 1, 0) + np.roll(under, -1, 0))
        table = g.lerp(table, under[k], (cling * g.step(.15, .6, share))[:, None])
    rope_ = g.tube(name, tile, path, radius, colour, 6, seed=seed, kind='cord')
    rope_.w = np.concatenate((np.repeat(table, 6, axis=0), table[:1], table[-1:]))
    w.add(rope_)
    if press:
        straw = w.named(press)[0]
        near = np.linalg.norm(straw.v[:, None] - loop[None], axis=2)
        i = near.argmin(axis=1)
        d = straw.v - loop[i]
        above = g.dot(d, out[i])
        beside = np.linalg.norm(d - above[:, None] * out[i], axis=1)
        down = np.maximum(above + radius + .003, 0.) * g.step(.065, .034, beside) * (above < .09)
        straw.v = straw.v - out[i] * down[:, None]
    at = int(bind * count)
    mid = path[[at + count * i for i in range(turns)]]
    c, a, d = mid.mean(axis=0), side[at], out[at]
    wide, deep = (np.abs((mid - c) @ q).max() + radius * 1.25 for q in (a, d))
    phi = np.linspace(0., 2 * np.pi * 5, 61)
    wrap = c + np.cos(phi)[:, None] * a * wide + np.sin(phi)[:, None] * d * deep + way[at] * ((phi / phi[-1] - .5) * .030)[:, None]
    tie = g.tube(name + ' binding', tile, wrap, radius * .38, bind_colour, 5, seed=seed + 1, kind='cord')
    w.add(g.rigid(tie, table[at]))


def limb_band(w, name, side='l', at=(.12, .18), colour='26303F', tile='Linen', joints=('lowerarm', 'hand'), folds=1.5,
              depth=.003, thick=.0035, seed=15, columns=28, rows=8, slope=.012, cord_colour=None, swell=3, tight=True,
              cinch=.0, wear=.3, stiff=.15):
    """Cloth or hide wound round a forearm, an upper arm or a shin. at: metres from the first joint.

    stiff: 0 bends with the sleeve below, 1 keeps its round shape.
    """
    b = w.body
    chart = w.limb(*joints, side, at[0] - .03, at[1] + .03, swell=swell) if joints[0].startswith(('upper', 'lower')) \
        else _shin(w, joints, side, at, swell)
    span = at[1] - at[0]
    if joints[0].startswith('upper'):      # near the armpit the measuring rays may meet the flank
        chart.r = np.minimum(chart.r, 1.25 * np.median(chart.r, axis=1, keepdims=True))
    turn = np.linspace(-np.pi, np.pi, columns, endpoint=False)
    y = np.linspace(0., 1., rows)
    long = at[0] + y[:, None] * span + slope * np.sin(turn)[None]
    crease = np.abs(np.sin(np.pi * (folds * y[:, None] + .5 * turn[None] / np.pi + .12 * np.sin(3 * turn + seed)))) ** .5
    edge = 1. - np.abs(2. * y[:, None] - 1.) ** 8
    t = (long - (at[0] - .03)) / (span + .06)
    p = chart.point(np.tile(turn, (rows, 1)), t, edge * (thick + depth * crease) - .0015 - cinch * np.sin(np.pi * y)[:, None])
    p = g.clear(p.reshape(-1, 3), b.outer(side) if joints[0].startswith(('upper', 'lower')) else b.outer(), .0012, .03, 2).reshape(p.shape)
    dye = g.paint(p, colour, seed)
    dye[:, :3] *= (.68 + .32 * crease.ravel())[:, None]
    piece = g.ring_sheet(name, tile, p, dye, inner=False, wear=wear)
    piece.uv = piece.uv[..., ::-1]
    weights = b.outer('all').weigh(p.reshape(-1, 3)).reshape(rows, columns, -1)
    if joints[0].startswith('upper'):      # nor may the band move with it
        own = weights @ b.reach > .6
        mean = weights[own].mean(axis=0) if own.any() else weights.mean(axis=(0, 1))
        weights = np.where(own[..., None], weights, mean)
    weights = np.repeat(weights.mean(axis=1, keepdims=True), columns, axis=1) * stiff + weights * (1. - stiff)
    w.add(g.spread_ring(piece, weights))
    g.wear_layer(b, p, weights, tight, closed=True)
    if cord_colour:
        for k, a in enumerate((.3, .7)):
            path = chart.point(turn, a * span / (span + .06) + .03 / (span + .06), thick + depth + .0012)
            tie = g.tube(f'{name} cord', 'Rope', path, .0016, cord_colour, 5, closed=True, seed=seed + k, kind='cord')
            row = np.interp(a, y, np.arange(rows)).astype(int)
            tie.w = np.repeat(weights[row], 5, axis=0)
            w.add(tie)
        c, n = chart.point(.35, .5, thick + depth + .002), chart.direction(.35)
        thong(w, f'{name} knot', c, n, chart.axis, weights[rows // 2, columns // 2], cord_colour, .0015, .006, (.05, .04), seed)


def boot_top(w, name, side, cut, top, lean=.010, gap=.0085, colour='24211F', tile='Leather', welt=.004, thick=.003, columns=36,
             rows=6, wear=.35, seed=17):
    """The top of a boot whose sculpted edge is ragged: the shaft ends at a level cut, and an even ring goes on from there.

    cut: height of the level cut, made before with remove(). top: height of the new edge, lean: how much higher it is in front
    than behind. gap: how far the edge stands off the trousers all round. welt: radius of the rolled hem. Shaft, ring and
    trousers move together, for the ring takes the weights of the trouser leg inside it.
    """
    b, leg = w.body, w.named(f'Trouser leg_{side}')[0]
    ids = leg.faces
    leg_skin = g.Skin(leg.v, np.concatenate((ids[:, :3], ids[ids[:, 3] >= 0][:, [0, 2, 3]])), g.dense(leg.w))
    mine = b.share('calf', 'foot', 'thigh', tail='_' + side) > .5
    shaft = b.tree(b.faces(mine) & ~b.gone)
    ring = shaft.v[np.unique(shaft.tri)]
    ring = ring[abs(ring[:, 2] - cut) < .012]
    c = np.r_[(ring[:, :2].min(axis=0) + ring[:, :2].max(axis=0)) / 2., cut]
    low, high = cut - .014, top + lean
    turn = np.linspace(-np.pi, np.pi, columns, endpoint=False)

    def radii(skin, a, z):
        return g.Chart(skin, (*c[:2], a), (*c[:2], z), (0., -1., 0.), 8, columns, reach=.16, smooth=6)

    # Over the shaft it takes the envelope, so that a sewn ridge does not cut through its lower edge.
    under, inside = radii(shaft, cut - .022, cut - .002), radii(leg_skin, cut + .010, high).r
    old = under.raw.max(axis=0)
    old = np.maximum(old, np.maximum(np.roll(old, 1), np.roll(old, -1)))
    old = np.maximum(under.swell(4).r.max(axis=0), .5 * old + .25 * (np.roll(old, 1) + np.roll(old, -1)))
    y = np.linspace(0., 1., rows)[:, None]
    z = g.lerp(low, top + lean * np.cos(turn)[None] * .5, y)
    at = np.clip((z - cut - .010) / (high - cut - .010), 0., 1.) * 7.
    k = np.minimum(at.astype(int), 6)
    column = np.arange(columns)[None]
    leg_r = g.lerp(inside[k, column], inside[k + 1, column], at - k)
    r = g.lerp(old[None] + .0012 + thick / 2., leg_r + gap, g.step(.12, .9, y))
    r = np.maximum(r, np.where(z < cut, old[None] + .001, leg_r + .004))
    out = np.stack((np.sin(turn), -np.cos(turn)), axis=1)
    p = np.concatenate((c[:2] + r[..., None] * out[None], z[..., None]), axis=-1)
    table = g.lerp(np.repeat(shaft.weigh(p[0]).mean(axis=0)[None], columns, axis=0)[None], leg_skin.weigh(p.reshape(-1, 3)).reshape(rows, columns, -1),
                   g.step(.0, .6, y)[..., None])
    for _ in range(6):
        table = .5 * table + .25 * (np.roll(table, 1, 1) + np.roll(table, -1, 1))
    piece = g.ring_sheet(name, tile, p, g.paint(p, colour, seed), thick=thick, wear=wear)
    w.add(g.spread_ring(piece, table))
    roll = g.tube(f'{name} welt', tile, p[-1], welt, colour, 8, closed=True, seed=seed + 1, wear=wear, kind='cloth')
    roll.w = np.repeat(table[-1], 8, axis=0)
    w.add(roll)
    far = leg_skin.nearest(p[-1])[3]
    print(f'BOOT TOP {name}: edge {1000. * far.min():.1f} to {1000. * far.max():.1f} mm outside the trousers', flush=True)


def _shin(w, joints, side, at, swell):
    b = w.body
    a, c = b.joint(f'{joints[0]}_{side}'), b.joint(f'{joints[1]}_{side}')
    way = g.unit(c - a)
    mine = b.share('calf', 'foot', 'thigh', tail='_' + side) > .5
    chart = g.Chart(b.tree(b.faces(mine) & ~b.gone), a + way * (at[0] - .03), a + way * (at[1] + .03), (0., -1., 0.), 24, 48, reach=.16)
    return chart.swell(swell)


def _panels(w, on):
    """Finished panels as one surface with their weights."""
    from costume_shell import _cover
    v, tri, table, base = [], [], [], 0
    for name in [on] if isinstance(on, str) else on:
        made = _cover(w, name)
        count = len(made['v'])
        v.append(made['v'])
        tri.append(made['tri'] + base)
        table.append(g.dense(w.named(name)[0].w)[:count])
        base += count
    return g.Skin(np.concatenate(v), np.concatenate(tri), np.concatenate(table))


def knot(w, name, at, colour, tile='Hemp', size=.022, tails=(.30, .24), wide=.055, spread=22., seed=25, torn=.01, fray=None,
         lean=0., dirt=None, zone='trunk', fade=None, on=None):
    """A tied cloth: a gathered loop over the sash and two tails that are cut, draped and hemmed.

    on: the finished panels its tails lie on. The tails then move with them.
    """
    b = w.body
    c = w.spot(at)
    skin = b.outer(zone)
    n = skin.nearest(c[None])[1][0]
    n = g.unit(n * [1., 1., .2])
    up = np.array([0., 0., 1.])
    s = g.unit(np.cross(up, n))
    t = w.skin_weights(c[None], zone, 1.)[0]
    a = np.linspace(0., 2 * np.pi, 16, endpoint=False)
    slant = np.radians(12. + lean)
    v = up * np.cos(slant) + s * np.sin(slant)
    gather = lambda x: 1. + .17 * np.cos(5. * x + 1.)
    loop = c + n * (.004 + .45 * size) + (np.cos(a)[:, None] * v * size * .78 + np.sin(a)[:, None] * n * size * .52)
    piece = g.tube(name, tile, loop, size * .48, colour, 10, closed=True, profile=gather, seed=seed, wear=.3, kind='cloth')
    w.add(g.rigid(piece, t))
    for k, long in enumerate(tails):
        sign = 1. if k == 0 else -1.
        rows, cols = int(round(long / .022)) + 1, 8
        y, x = np.linspace(0., long, rows)[:, None], np.linspace(-.5, .5, cols)[None]
        grow = g.lerp(.34, 1., g.step(0., .10, y))
        lay = np.radians(spread) * sign
        down = -up * np.cos(lay) + s * np.sin(lay)
        across = s * np.cos(lay) + up * np.sin(lay)
        # The top is pleated into the knot and opens out within a hand's breadth.
        fold = (1. - g.step(0., .13, y)) * wide * .16 * np.where(np.arange(cols) % 2 == 0, 1., -1.)[None]
        start = c + n * (.010 + .004 * k) - up * size * .55 + s * sign * size * .25
        p = start + y[..., None] * down + (x * wide * grow)[..., None] * across + (fold + .010 + .10 * y)[..., None] * n
        p = g.clear(p.reshape(-1, 3), skin, .008, .06, 2).reshape(p.shape)
        pins = np.zeros((rows, cols))
        pins[:2] = 1.
        low = p[..., 2].min() - long * .3
        form = w.trunk(max(low, .12), c[2] + .05, rows=30, smooth=2).skirt(.003)
        p = form.off(p, .005)
        q = g.drape(p, pins, [form.mesh()], f'{w.p.i:02d}_tail{seed}_{k}', frames=55, bend=.35, mass=.3)
        # Take out the crumples of the solver and keep the hang.
        for _ in range(5):
            m = q.copy()
            m[2:-1] = .25 * q[1:-2] + .5 * q[2:-1] + .25 * q[3:]
            m[2:, 1:-1] = .25 * m[2:, :-2] + .5 * m[2:, 1:-1] + .25 * m[2:, 2:]
            q = m
        q = form.off(q, .004)
        u = np.tile(x * wide + wide / 2, (rows, 1))
        vv = np.tile(y, (1, cols))
        # Tails on the hips follow the legs, tails on the chest the clothes under them.
        under = (lambda q: _panels(w, on).weigh(np.asarray(q).reshape(-1, 3))) if on else w.leg_weights if c[2] < w.landmarks()['waist'] + .10 else lambda q: w.skin_weights(q, 'trunk', 1.).reshape(-1, len(b.names))
        weigh = lambda q: g.lerp(np.repeat(t[None], q.shape[0] * q.shape[1], axis=0), under(q),
                                 np.repeat(g.step(.02, .12, np.linspace(0., long, q.shape[0])), q.shape[1])[:, None])
        w.finish(f'{name} tail {k + 1}', tile, q, u, vv, colour, seed + k, torn=torn, fray=fray, weigh=weigh, dirt=dirt, fade=fade,
                 wear=.4, keep=False)


def case(w, name, at, long=.34, radius=.034, lean=30., colour='4A3526', tile='Leather', ring_colour='7A6238', seed=80, sides=16):
    """A stiff round case for papers, hung at the hip. Straps may end on its rings, "<name> upper" and "<name> lower".

    lean: degrees from upright, its upper end towards the back.
    """
    b = w.body
    c = w.spot(at)
    n = b.outer('trunk').nearest(c[None])[1][0]
    n = g.unit(n * [1., 1., 0.])
    side = np.cross((0., 0., 1.), n)
    way = np.array([0., 0., 1.]) * np.cos(np.radians(lean)) + side * np.sin(np.radians(lean))
    c = c + n * (radius + .006)
    path = c + way * np.linspace(-.5, .5, 9)[:, None] * long
    table = w.leg_weights(c[None], .35)[0]
    # The lid is a little wider, and both ends are closed.
    size = np.array([.86, 1., 1., 1., 1., 1.09, 1.09, 1.09, .92]) * radius
    w.add(g.rigid(g.tube(name, tile, path, size, colour, sides, seed=seed, wear=.45, kind='small'), table))
    for k, t in enumerate((-.42, .17)):
        turn = np.linspace(0., 2 * np.pi, 20, endpoint=False)
        x = g.unit(np.cross(way, n))
        hoop = c + way * t * long + (np.cos(turn)[:, None] * n + np.sin(turn)[:, None] * x) * radius * (1.03 if k == 0 else 1.11)
        w.add(g.rigid(g.tube(f'{name} hoop', 'Bronze', hoop, .0024, ring_colour, 6, closed=True, seed=seed + k, wear=.5, kind='small'), table))
    w.rings = getattr(w, 'rings', {})
    for k, (t, label) in enumerate(((.30, 'upper'), (-.28, 'lower'))):
        o = c + way * t * long - n * radius * .2 + g.unit(np.cross(n, way)) * radius * 1.15 * (1. if t > 0 else -1.)
        turn = np.linspace(0., 2 * np.pi, 16, endpoint=False)
        loop = o + .011 * (np.cos(turn)[:, None] * way + np.sin(turn)[:, None] * g.unit(np.cross(n, way)))
        w.add(g.rigid(g.tube(f'{name} ring {label}', 'Bronze', loop, .0022, ring_colour, 6, closed=True, seed=seed + 5 + k, wear=.5, kind='small'), table))
        w.rings[f'{name} {label}'] = o, n, way, table, .011


def rivets(w, name, at, wide=.0055, high=.0032, colour='5A4A31', seed=85, on=None):
    """Bronze rivets at way points, for the corners of a hide apron or a strap end. on: the panel whose face they sit on."""
    skin = w.body.outer('trunk')
    if on:
        made = w.named(on)[0]
        rows, cols = made.notes['grid'][:2]
        face = made.v[:rows * cols].reshape(rows, cols, 3)
        bed = g.Bed(face, away=w.spine(face[..., 2].mean()))
    for k, row in enumerate(at):
        c = w.spot(row)
        n = skin.nearest(c[None])[1][0]
        if on:
            q = int(np.argmin(np.linalg.norm(face.reshape(-1, 3) - c, axis=1)))
            _dome(w, f'{name} {k + 1}', face.reshape(-1, 3)[q], bed.n.reshape(-1, 3)[q], wide, high, colour, seed + k)
            g.rigid(w.pieces[-1], made.w[q])
            continue
        _dome(w, f'{name} {k + 1}', c, n, wide, high, colour, seed + k)
        # Below the waist it sits on cloth that follows the legs.
        if c[2] < w.landmarks()['waist']:
            g.rigid(w.pieces[-1], w.leg_weights(c[None])[0])
