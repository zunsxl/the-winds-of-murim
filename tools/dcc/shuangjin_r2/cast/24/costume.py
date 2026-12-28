"""Steps of 24's own: slits in a coat whose hem is torn, and the slit behind stays closed while the person stands."""
import numpy as np

import garment as g


def remember_hang(w, names, pose='stance'):
    """Keep how these panels hang in `pose`, before their weights change. hang_again() brings them back to it."""
    b = w.body
    w.hung = {p.name: b.move(p.v, g.dense(p.w), pose) for p in w.pieces if p.name.startswith(tuple(names))}


def hang_again(w, pose='stance', below=None):
    """The panels of remember_hang() hang in `pose` as they did, with their new weights. A half that follows its own leg would
    leave a slit open there, because the person stands with one leg aside.
    below: [low, high], only the cloth under the armour's edge does it, between these heights it fades out.
    """
    b = w.body
    for piece in w.pieces:
        if piece.name in w.hung:
            move = b.unpose(w.hung[piece.name], g.dense(piece.w), pose) - piece.v
            if below:
                move = move * g.step(below[1], below[0], piece.v[:, 2])[:, None]
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
            print(f'HANG AGAIN {piece.name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def under_armour(w, names, much, seam, low, high):
    """Draw a coat in where armour lies over it. The plates follow the thigh less than the cloth, most of all at the side.

    much, seam: metres in front and behind, and how much more at the side seam. low, high: [begin, full] and [full, end] heights.
    """
    for piece in w.pieces:
        if not piece.name.startswith(tuple(names)):
            continue
        z = piece.v[:, 2]
        out = g.unit((piece.v - w.spine(z)) * [1., 1., 0.])
        size = (much + seam * np.abs(out[:, 0]) ** 3) * g.step(low[0], low[1], z) * g.step(high[1], high[0], z)
        move = -out * size[:, None]
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'UNDER ARMOUR {piece.name}: by at most {1000. * size.max():.0f} mm', flush=True)


def flat_hide(piece, far=.008):
    """Put a lone point that the settling threw aside back between its four neighbours, on both faces of the hide."""
    rows, cols, _ = piece.notes['grid']
    size = rows * cols
    p = piece.v[:size].reshape(rows, cols, 3)
    middle = .25 * (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:])
    off = np.linalg.norm(p[1:-1, 1:-1] - middle, axis=2)
    for r, c in np.argwhere(off > far) + 1:
        if off[r - 1, c - 1] < off[max(r - 2, 0):r + 1, max(c - 2, 0):c + 1].max():
            continue            # its neighbour is the one that stands out
        for start in (0, size):
            k = start + r * cols + c
            move = .25 * piece.v[[k - 1, k + 1, k - cols, k + cols]].sum(axis=0) - piece.v[k]
            piece.v[k] += move
            if piece.near is not None:
                piece.near[k] += move
        print(f'FLAT HIDE {piece.name}: row {r}, column {c} by {1000. * off[r - 1, c - 1]:.0f} mm', flush=True)


def slit_fold(w, right, left, name, middle=-.002, ahead=.038, above=.885, top=.725, full=.65, deep=.15, under=.014, back=.0045):
    """Close the front slit of the under-coat with a strip of its own cloth, folded in behind the two edges.

    While the person stands the fold lies between the legs and the slit looks as before. In a step the edges part, and the strip
    comes out between them and covers the forward leg. Each side carries the weights of its own edge, so nothing pulls the panels.
    ahead: metres by which the left half stands further to the left in front.
    middle: x of the plane in which the legs pass each other, where the fold hangs. above: height where the strip begins, out of sight, top: where it starts to
    fold, full: where
    the fold reaches its depth, under: how far it runs in behind the panels.
    """
    edges = []
    for piece, inner in zip(w.named([right, left]), (np.argmax, np.argmin)):
        rows, cols, _ = piece.notes['grid']
        size = rows * cols
        p = .5 * (piece.v[:size] + piece.v[size:2 * size]).reshape(rows, cols, 3)
        c = 0 if inner(p[rows // 2:, [0, -1], 0].mean(axis=0)) == 0 else cols - 1
        order = np.argsort(-p[:, c, 2])
        edges.append((p[order, c], g.dense(piece.w)[:size].reshape(rows, cols, -1)[order, c], piece.dye[:size].reshape(rows, cols, -1)[order, c]))
    low = max(q[0][-1, 2] for q in edges) + .004
    z = np.r_[np.linspace(above, top, 8)[:-1], np.linspace(top, low, 30)]
    at = lambda q, k: np.stack([np.interp(-z, -q[0][:, 2], column) for column in q[k].T], axis=1)
    (a, wa, da), (b, wb, db) = (tuple(at(q, k) for k in range(3)) for q in edges)
    depth = .004 + deep * g.step(top, full, z)
    # Down one side of the fold and up the other, with a flat lap behind either panel.
    t = np.r_[0., np.linspace(.06, .485, 6), np.linspace(.515, .94, 6), 1.]
    shape = np.r_[0., .92 * (1. - abs(2. * t[1:-1] - 1.)) + .08 * np.sin(np.pi * t[1:-1]), 0.]
    across = np.r_[-under, np.linspace(-.001, .0035, 6), np.linspace(-.0035, .001, 6), under]
    side = np.r_[np.zeros(7), np.ones(7)]
    p = g.lerp(a[:, None], b[:, None], side[None, :, None])
    p[..., 0] = g.lerp(p[..., 0], middle, g.step(.02, .22, shape)[None] * g.step(top, full, z)[:, None]) + across
    # The left leg swings inwards. Its half of the fold turns aside in front, to pass between the edge of the right tasset and that leg.
    p[..., 0] += ahead * (side * g.step(.55, .85, t))[None] * g.step(top + .01, full, z)[:, None] * g.step(.40, .50, z)[:, None]
    p[..., 1] = np.maximum(a[:, 1:2], b[:, 1:2]) + back + depth[:, None] * shape
    # Its hem is worn unevenly, like the hems beside it.
    p[..., 2] += .011 * g.step(low + .07, low, z)[:, None] * (g.noise(np.c_[37. * t, 0. * t, 0. * t], 1., 7) - .3)[None]
    u = np.c_[np.zeros(len(z)), np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), axis=1)]
    v = np.r_[np.zeros((1, len(t))), np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=2), axis=0)]
    dye = g.lerp(da[:, None], db[:, None], t[None, :, None])
    dye[..., :3] *= .9
    strip = g.sheet(name, w.named(right)[0].tile, p, u, v, dye, thick=.0016, hem=.0002, out=[0., -1., 0.])
    share = g.lerp(.5, side, abs(2. * t - 1.))        # the bottom of the fold hangs between both legs
    w.add(g.spread(strip, g.lerp(wa[:, None], wb[:, None], share[None, :, None])))
    print(f'SLIT FOLD {name}: {len(z)} rows from {top:.2f} to {low:.2f} m, {1000. * deep:.0f} mm deep', flush=True)


def beside_flap(piece):
    """Draw the upper inner edge of a left coat front to the left, so that in a step it comes forward beside the right tasset and not
    through it. Every row closes up evenly towards the hip."""
    if 'grid' not in piece.notes:
        return
    rows, cols, ring = piece.notes['grid']
    size = rows * cols
    p = .5 * (piece.v[:size] + piece.v[size:2 * size]).reshape(rows, cols, 3)
    x, z = p[..., 0], p[..., 2]
    edge = x.min(axis=1, keepdims=True)
    if piece.name.startswith('Under'):
        goal = .019 + .014 * g.step(.54, .62, z) + .027 * g.step(.655, .70, z)
    else:
        goal = -.014 + .042 * g.step(.60, .70, z) * g.step(.93, .86, z)
    move = np.zeros((rows, cols, 3))
    move[..., 0] = (goal - edge).clip(0.) * (1. - (x - edge) / (.17 - edge)).clip(0., 1.)
    move = move.reshape(-1, 3)
    move = np.concatenate((move, move, move[ring]))
    piece.v = piece.v + move
    if piece.near is not None:
        piece.near = piece.near + move


def triangles(piece):
    f = np.asarray(piece.faces)
    return np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]]))


def carry_up(w, name, under, high=.90, inset=.0075, spacing=.03):
    """Give a panel of the under-coat the cloth above its upper edge, up behind the blue coat and the scales.

    coat() leaves out what the layer above always covers. In a step the slits open, and there the panel ended in a free corner in the air.
    The new rows lie on the inner side of the panel `under` and take its weights, so that it covers them in every pose.
    """
    piece, coat = w.named(name)[0], w.named(under)[0]
    rows, cols, ring = piece.notes['grid']
    size = rows * cols
    grid = lambda a: np.asarray(a)[:size].reshape(rows, cols, -1)
    face, back = grid(piece.v), piece.v[size:2 * size].reshape(rows, cols, 3)
    old = .5 * (face + back)
    skin = g.Skin(coat.v, triangles(coat), g.dense(coat.w))
    axis = np.array([0., .015])
    top = old[0]
    count = int(round((high - top[:, 2].mean()) / spacing))
    turn = np.unwrap(np.arctan2(top[:, 0] - axis[0], -(top[:, 1] - axis[1])))
    far = np.linalg.norm(top[:, :2] - axis, axis=1)
    more, table = np.empty((count, cols, 3)), np.empty((count, cols, piece.w.shape[1]))
    own = g.dense(piece.w)[:size].reshape(rows, cols, -1)[0]
    for k in range(count):                      # from the old edge upwards
        z = top[:, 2] + (high - top[:, 2]) * (k + 1) / count
        out = np.c_[np.sin(turn), -np.cos(turn), np.zeros(cols)]
        hit, _ = skin.ray(np.c_[np.tile(axis, (cols, 1)), z], out, .5)
        reach = np.linalg.norm(hit[:, :2] - axis, axis=1) - inset
        found = np.flatnonzero(np.isfinite(reach))
        reach = np.interp(np.arange(cols), found, reach[found])
        part = g.step(0., .075, z - top[:, 2])
        r = g.lerp(far, np.minimum(reach, far + .01), part)
        more[k] = np.c_[axis + out[:, :2] * r[:, None], z]
        table[k] = g.lerp(own, skin.weigh(more[k]), g.step(0., .06, z - top[:, 2])[:, None])
    p = np.concatenate((more[::-1], old))
    uv = np.zeros((len(piece.v), 2))
    uv[np.asarray(piece.faces).ravel()] = np.asarray(piece.uv).reshape(-1, 2)      # a triangle ends in -1, which no grid point is
    uv = uv[:size].reshape(rows, cols, 2)
    step = np.linalg.norm(p[1:count + 1] - p[:count], axis=2).mean(axis=1)
    above = uv[0, :, 1].mean() - np.cumsum(step[::-1])[::-1]
    u = np.concatenate((np.repeat(uv[:1, :, 0], count, axis=0), uv[..., 0]))
    v = np.concatenate((np.repeat(above[:, None], cols, axis=1), uv[..., 1]))
    dye = np.concatenate((np.repeat(grid(piece.dye)[:1], count, axis=0), grid(piece.dye)))
    middle = p.mean(axis=(0, 1)) - [*axis, p[..., 2].mean()]
    thick = float(np.median(np.linalg.norm(face - back, axis=2)))
    whole = g.sheet(name, piece.tile, p, u, v, dye, thick=thick, hem=0., out=middle, kind=piece.kind)
    R, new = rows + count, (rows + count) * cols
    ring_new = whole.notes['grid'][2]
    shift = count * cols
    whole.v[shift:new], whole.v[new + shift:2 * new] = piece.v[:size], piece.v[size:2 * size]
    where = {int(q): j for j, q in enumerate(ring)}
    for j, q in enumerate(ring_new):            # the torn edge keeps its lip
        if q >= shift + cols:
            whole.v[2 * new + j] = piece.v[2 * size + where[int(q) - shift]]
    g.spread(whole, np.concatenate((table[::-1], g.dense(piece.w)[:size].reshape(rows, cols, -1))))
    whole.smooth = piece.smooth
    w.pieces[w.pieces.index(piece)] = whole
    print(f'CARRY UP {name}: {count} rows, up to {high:.2f} m', flush=True)


def strap_on_hide(w, name='Right shoulder strap', on='Hide yoke', gap=.0022, reach=.03):
    """Lift a strap that has sunk into the hide until all of it lies on top, with its rivets. It moves with the hide where it lies on it."""
    hide = w.named(on)[0]
    skin = g.Skin(hide.v, triangles(hide), g.dense(hide.w))
    strap = [q for q in w.pieces if q.name.startswith(name)]
    main = next(q for q in strap if q.name == name)
    middle = np.array([.03, 1.40])
    way = lambda v: np.arctan2(v[:, 1] - middle[0], v[:, 2] - middle[1])          # along the strap, from the chest over the shoulder
    tri = triangles(main)
    line = np.linspace(way(main.v).min(), way(main.v).max(), 61)
    total = np.zeros((61, 3))
    for _ in range(4):
        v = main.v + np.stack([np.interp(way(main.v), line, total[:, k]) for k in range(3)], axis=1)
        q = np.concatenate((v, v[tri].mean(axis=1), v[tri[:, :2]].mean(axis=1), v[tri[:, 1:]].mean(axis=1)))
        on_, n, _, d = skin.nearest(q)
        # The strap has two sides. The lower one has to clear the hide.
        near = abs(d) < reach
        need, normal = np.zeros(61), np.zeros((61, 3))
        at = np.clip(np.searchsorted(line, way(q)), 0, 60)
        for k in range(61):
            mine = near & (abs(at - k) <= 1)
            if mine.any():
                need[k] = max(gap - d[mine].min(), 0.)
                normal[k] = n[mine].mean(axis=0)
        if need.max() < 2e-4:
            break
        wide = np.max([np.interp(np.arange(61) + j, np.arange(61), need) for j in range(-3, 4)], axis=0)
        soft = np.convolve(np.pad(wide, 3, 'edge'), np.ones(7) / 7., 'valid')
        has = np.linalg.norm(normal, axis=1) > 1e-6
        normal = g.unit(np.stack([np.interp(np.arange(61), np.flatnonzero(has), normal[has, k]) for k in range(3)], axis=1))
        for _ in range(6):
            normal = g.unit(np.concatenate((normal[:1], .25 * normal[:-2] + .5 * normal[1:-1] + .25 * normal[2:], normal[-1:])))
        total += normal * soft[:, None]
    lying = np.zeros(61)
    d = skin.nearest(main.v)[3]
    for k in range(61):
        mine = abs(np.clip(np.searchsorted(line, way(main.v)), 0, 60) - k) <= 1
        lying[k] = g.step(.022, .010, abs(d[mine]).min()) if mine.any() else 0.
    for piece in strap:
        a = way(piece.v)
        piece.v = piece.v + np.stack([np.interp(a, line, total[:, k]) for k in range(3)], axis=1)
        share = np.interp(a, line, lying)[:, None]
        piece.w = g.lerp(g.dense(piece.w), skin.weigh(piece.v), share)
        piece.near = None
    print(f'STRAP ON HIDE {name}: lifted by at most {1000. * np.linalg.norm(total, axis=1).max():.1f} mm', flush=True)


def tilt_plates(w, name, most=8.):
    """Turn the scales on the thigh out a little at their lower ends. When the leg lifts the panel, the rows close up there, and the upper
    ends of a row came through the row above it. Holes and lacing go with their scale. most: degrees."""
    plates = w.named(name)[0]
    tri = triangles(plates)
    island = np.arange(len(plates.v))
    while True:                                 # the lowest number of each scale
        least = np.minimum.reduce([island[tri[:, k]] for k in range(3)])
        now = island.copy()
        for k in range(3):
            np.minimum.at(now, tri[:, k], least)
        now = now[now]
        if (now == island).all():
            break
        island = now
    ids, own = np.unique(island, return_inverse=True)
    count = np.bincount(own)
    c = np.stack([np.bincount(own, plates.v[:, k]) / count for k in range(3)], axis=1)
    high, low = np.full(len(ids), -9.), np.full(len(ids), 9.)
    np.maximum.at(high, own, plates.v[:, 2])
    np.minimum.at(low, own, plates.v[:, 2])
    pivot = g.lerp(high, low, .3)               # the upper end goes in as the lower one comes out
    out = g.unit((c - [.12, .02, 0.]) * [1., 1., 0.])
    angle = np.radians(most) * g.step(.30, .24, c[:, 0]) * g.step(.10, -.02, c[:, 1])
    def turned(v, of):
        return v + out[of] * (np.tan(angle[of]) * (pivot[of] - v[:, 2]))[:, None]
    first = plates.v.copy()
    plates.v = turned(plates.v, own)
    plates.near = None
    for piece in w.pieces:
        if piece.name in (f'{name} holes', f'{name} lacing'):
            _, _, face, _ = g.Skin(first, tri).nearest(piece.v)
            piece.v = turned(piece.v, own[tri[face, 0]])
            piece.near = None
    print(f'TILT PLATES {name}: {int((angle > .01).sum())} of {len(ids)} by up to {most:.0f} degrees', flush=True)


def dress(w):
    """Repair the hide of the shoulder, turn the loose corners of the under-coat away from the feet and close its front slit."""
    corners = {'Under coat right back': ([.006, .269, .363], [.14, .145, .175], [-.033, -.005, 0.]),
               'Under coat left back': ([.045, .174, .332], [.145, .145, .211], [.020, .014, 0.]),
               'Under coat left front': ([.021, -.212, .350], [.11, .08, .13], [.030, .010, .022]),
               'Under coat right front': ([.009, -.198, .325], [.11, .08, .14], [-.036, -.002, .004])}
    for piece in w.pieces:
        name = piece.name.removesuffix(' fray')
        if name == 'Hide yoke':
            flat_hide(piece)
            continue
        if name in ('Coat left front', 'Under coat left front'):
            beside_flap(piece)
        if name.startswith('Left tasset'):
            # Its inner edge settles a little too far forward and would lie on the right tasset, which goes over it.
            x, y, z = piece.v.T
            move = np.zeros_like(piece.v)
            move[:, 1] = .014 * g.step(.11, .035, x) * g.step(1.01, .82, z) * (y < 0.)
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
        if name in corners:
            # Turn the exposed inner corners out of the way of the passing foot, with their torn ends.
            at, reach, shift = corners[name]
            move = g.step(1., .3, np.linalg.norm((piece.v - at) / reach, axis=1))[:, None] * shift
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
    for side in ('right back', 'left back', 'right front', 'left front'):
        carry_up(w, f'Under coat {side}', f'Coat {side}')
    slit_fold(w, 'Under coat right front', 'Under coat left front', 'Under coat front fold')
    strap_on_hide(w)
    tilt_plates(w, 'Left tasset')


OWN = {'remember_hang': remember_hang, 'hang_again': hang_again, 'under_armour': under_armour}
