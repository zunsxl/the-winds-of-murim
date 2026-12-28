"""Steps of 03's own: a loose end of the old belt goes, and the left thigh gives way behind the apron. Last of all the jacket closes
under the sling, its skirt moves with the apron over it, and the sling holds the tool roll in two sewn loops."""
import numpy as np

import garment as g
import strip


def drop_crumb(w, at, most=300, reach=.03):
    """Take away one small part of the sculpt that comes loose when the build cuts away what lies deep under the clothes.

    at: a place on it, in the bind pose. most: its largest number of points. It does its work after that cut, for before it the
    part still hangs together with the body. When nothing loose is there, it says so and the build goes on.
    """
    b, usual = w.body, w.body.conceal

    def conceal(*a, **k):
        usual(*a, **k)
        left = np.flatnonzero(~b.gone)
        label = strip.islands(len(b.v), b.tri[left])
        used = np.zeros(len(b.v), bool)
        used[b.tri[left]] = True
        near = used & (np.linalg.norm(b.v - np.asarray(at), axis=1) < reach)
        size = np.bincount(label[used], minlength=label.max() + 1)
        small = [k for k in np.unique(label[near]) if size[k] <= most]
        crumb = np.isin(label[b.tri[left][:, 0]], small)
        b.gone[left[crumb]] = True
        if small:
            print(f'DROP CRUMB: {len(small)} part, {int(size[small].sum())} points', flush=True)
        else:
            print(f'DROP CRUMB: nothing loose near {at}, parts there have {[int(size[k]) for k in np.unique(label[near])]} points', flush=True)

    b.conceal = conceal


def calm_sash(w, name, at, reach, rounds, down):
    """Take a lump out of a sash that was wound over something which is gone later, here the loose end of the old belt.

    at: its middle in the bind pose, reach: metres round it. Points move sideways, or down, never up, or one would look under the
    edge. down: how much lower the lower edge hangs there. What lies under the sash has to give way afterwards: settle().
    """
    piece = w.named(name)[0]
    v, e = piece.v.copy(), g.edges_of(np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)[:, :3])
    k = g.step(reach, .45 * reach, np.linalg.norm(v - np.asarray(at), axis=1))[:, None]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    for _ in range(rounds):
        mean = np.stack([np.bincount(e[:, 0], v[e[:, 1], c], len(v)) + np.bincount(e[:, 1], v[e[:, 0], c], len(v)) for c in range(3)], axis=1) / count
        way = mean - v
        way[:, 2] = np.minimum(way[:, 2], 0.)
        v += .6 * k * way
    turn = np.degrees(np.arctan2(v[:, 0], -v[:, 1]))
    low = np.array([v[abs((turn - q + 180.) % 360. - 180.) < 7., 2].min() for q in turn])
    v[:, 2] -= down * k[:, 0] * g.step(.030, .004, v[:, 2] - low)
    move = v - piece.v
    piece.v = v
    if piece.near is not None:
        piece.near = piece.near + move
    print(f'CALM SASH {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def triangles(piece):
    f = np.asarray(piece.faces)
    return np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]]))


def shift(piece, move):
    piece.v = piece.v + move
    if piece.near is not None:
        piece.near = piece.near + move


def middle(strap, cols):
    """The middle surface of a strap, its rows and the number of points of one side."""
    rows = (len(strap.v) + 4 - 2 * cols) // (2 * cols + 2)
    size = rows * cols
    return .5 * (strap.v[:size] + strap.v[size:2 * size]).reshape(rows, cols, 3), rows, size


def close_under(w, name, strap, over=.009, reach=.085, gap=.0015, cols=4):
    """Pull the lower end of a jacket's opening up until it ends behind the strap that crosses it, and the cloth below with it.

    over: how far above the lower edge of the strap. reach: how far from the rim the cloth still gives. The weave moves with it.
    """
    piece, belt = w.named(name)[0], w.named(strap)[0]
    p, _, _ = middle(belt, cols)
    front = (p[:, :, 1].max(axis=1) < -.15) & (abs(p[:, :, 0]).max(axis=1) < .12)
    q = p[front].reshape(-1, 3)
    x = np.linspace(-.09, .09, 61)
    # Lower edge of the strap above every x.
    edge = np.array([min((np.interp(k, q[c::cols, 0][::-1], q[c::cols, 2][::-1]) for c in (0, cols - 1))) for k in x])
    v, tri = piece.v, triangles(piece)
    n = np.zeros_like(v)
    cross = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    for k in range(3):
        np.add.at(n, tri[:, k], cross)
    n = g.unit(n)
    here = (v[:, 1] < -.15) & (abs(v[:, 0]) < .085) & (v[:, 2] > 1.0) & (v[:, 2] < 1.30)
    lip = here & (abs(n[:, 1]) < .5) & (v[:, 2] > 1.12) & (abs(v[:, 0]) < .065)
    near = np.full(len(v), 9.)
    near[here] = np.array([np.linalg.norm(v[lip][:, [0, 2]] - k, axis=1).min() for k in v[here][:, [0, 2]]])
    need = np.clip(np.interp(v[:, 0], x, edge) + over - v[:, 2], 0., .06)
    rim, free = near < .005, here & (near < reach)
    up = np.where(rim, need, 0.)
    e = g.edges_of(tri)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)
    for _ in range(600):
        mean = (np.bincount(e[:, 0], up[e[:, 1]], len(v)) + np.bincount(e[:, 1], up[e[:, 0]], len(v))) / count
        up = np.where(rim, need, np.where(free, mean, 0.))
    # The lip follows its strap edge without steps.
    for _ in range(4):
        mean = (np.bincount(e[:, 0], up[e[:, 1]], len(v)) + np.bincount(e[:, 1], up[e[:, 0]], len(v))) / count
        up = np.where(free, .5 * up + .5 * mean, 0.)
    # Over the chest it keeps its height above a smooth surface through the cloth around it.
    base = here & (n[:, 1] < -.6)
    f = lambda a, b: np.stack((np.ones_like(a), a, b, a * a, a * b, b * b, a ** 3, a * a * b, a * b * b, b ** 3), axis=1)
    fit = np.linalg.lstsq(f(v[base, 0], v[base, 2] - 1.15), v[base, 1], rcond=None)[0]
    z = v[:, 2] - 1.15
    move = np.zeros_like(v)
    move[:, 2] = up
    move[:, 1] = np.where(up > 0., (f(v[:, 0], z + up) - f(v[:, 0], z)) @ fit, 0.)
    # Behind the strap, not in it.
    for _ in range(6):
        now = v + move
        look = np.flatnonzero(here & (up > 1e-5))
        far = np.linalg.norm(now[look][:, None, [0, 2]] - q[None, :, [0, 2]], axis=2)
        k = far.argmin(axis=1)
        push = np.zeros(len(v))
        push[look] = np.clip(q[k, 1] + .002 + gap - now[look, 1], 0., .02) * g.step(.022, .012, far.min(axis=1))
        if push.max() < 3e-4:
            break
        soft = push.copy()
        for _ in range(3):
            soft = np.maximum(push, .5 * soft + .5 * (np.bincount(e[:, 0], soft[e[:, 1]], len(v)) + np.bincount(e[:, 1], soft[e[:, 0]], len(v))) / count)
        move[:, 1] += np.where(here, soft, 0.)
    # The inner side stays behind the outer one where the cloth was drawn together.
    now = v + move
    inside, outside = np.flatnonzero(here & (up > 1e-5) & (n[:, 1] > .3)), here & (n[:, 1] < -.3)
    if len(inside):
        shell = g.Skin(now, tri[outside[tri].all(axis=1)])
        hit, _ = shell.ray(np.c_[now[inside, 0], np.full(len(inside), -.35), now[inside, 2]], np.tile([0., 1., 0.], (len(inside), 1)))
        move[inside, 1] += np.nan_to_num(np.clip(hit[:, 1] + .0045 - now[inside, 1], 0., .015))
    # The weave keeps its size: every corner takes the place on the bolt that belongs to its new place.
    a, b, c = (piece.faces[:, k] for k in range(3))
    s, t = v[b] - v[a], v[c] - v[a]
    ss, st, tt = g.dot(s, s), g.dot(s, t), g.dot(t, t)
    det = np.maximum(ss * tt - st * st, 1e-18)[:, None]
    ds, dt = (s * tt[:, None] - t * st[:, None]) / det, (t * ss[:, None] - s * st[:, None]) / det
    grade = np.einsum('ni,nj->nij', piece.uv[:, 1] - piece.uv[:, 0], ds) + np.einsum('ni,nj->nij', piece.uv[:, 2] - piece.uv[:, 0], dt)
    size, total = np.linalg.norm(np.cross(s, t), axis=1), np.zeros((len(v), 2, 3))
    weight = np.zeros(len(v))
    for k in range(4):
        ok = piece.faces[:, k] >= 0
        np.add.at(total, piece.faces[ok, k], grade[ok] * size[ok, None, None])
        np.add.at(weight, piece.faces[ok, k], size[ok])
    grade = total / np.maximum(weight, 1e-15)[:, None, None]
    slide = np.einsum('nij,nj->ni', grade, move)
    piece.uv = piece.uv + np.where((piece.faces >= 0)[..., None], slide[np.maximum(piece.faces, 0)], 0.)
    shift(piece, move)
    print(f'CLOSE UNDER {name}: rim up by at most {1000. * need[rim].max():.0f} mm', flush=True)


def one_fold(w, name, under, pins, at=(.165, -.165, .705), reach=(.105, .10, .23), lift=.007, sink=.009, lump=(.165, -.16, .895)):
    """Let the hide go over the thigh in one broad fold: a little further out there, without the lump below the sash.

    under: the skirt behind it gives way by sink. pins: rivets, which stay on the surface.
    """
    piece = w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size = rows * cols
    p = (.5 * (piece.v[:size] + piece.v[size:2 * size])).reshape(rows, cols, 3)
    n = g.normals(p)
    n = n if np.mean(n[..., 1]) < 0. else -n
    for _ in range(12):
        q = np.pad(n, ((1, 1), (1, 1), (0, 0)), 'edge')
        n = g.unit(q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:])
    near = g.step(1., .15, np.linalg.norm((p - at) / reach, axis=-1))
    new = p + n * (lift * near)[..., None]
    calm = (g.step(.085, .035, np.linalg.norm(p - lump, axis=-1)) * g.step(.965, .945, p[..., 2]))[..., None]
    for _ in range(30):
        q = np.pad(new, ((1, 1), (1, 1), (0, 0)), 'reflect', reflect_type='odd')
        mean = .25 * (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:])
        new = new + .5 * calm * n * g.dot(mean - new, n)[..., None]
    move = (new - p).reshape(-1, 3)
    face = piece.v[:size].copy()
    for pin in [q for q in w.pieces if q.name.startswith(pins)]:
        k = np.linalg.norm(face - pin.v.mean(axis=0), axis=1).argmin()
        shift(pin, np.repeat(move[k:k + 1], len(pin.v), axis=0))
    shift(piece, np.concatenate((move, move, move[ring])))
    below = w.named(under)[0]
    far = np.linalg.norm((below.v - at) / reach, axis=1)
    flat = n.reshape(-1, 3)[np.array([np.linalg.norm(p.reshape(-1, 3) - q, axis=1).argmin() for q in below.v])]
    # The front corner of its hem goes deepest, for the knee pushes that forward.
    corner = g.step(.15, .04, np.linalg.norm((below.v - (.20, -.145, .62)) * (1., .6, .8), axis=1))
    shift(below, -flat * (sink * g.step(1., .3, far) + .013 * corner)[:, None])
    print(f'ONE FOLD {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def draw_back(w, name, much=((.93, 0.), (.85, .010), (.74, .032), (.62, .052)), over=.20):
    """Draw the front edge of a skirt back behind the edge of the hide above it. It reached so far under the hide that the lifted
    thigh pushed it through. much: height and metres along the cloth there, spread over the first part of its width."""
    piece = w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size = rows * cols
    face, back = piece.v[:size].reshape(rows, cols, 3), piece.v[size:2 * size].reshape(rows, cols, 3)
    p = .5 * (face + back)
    new = p.copy()
    for k in range(rows):
        s = g.lengths(p[k])
        most = np.interp(p[k, 0, 2], *np.array(much[::-1]).T)
        t = s + most * (1. - np.clip(s / over, 0., 1.)) ** 2
        new[k] = np.stack([np.interp(t, s, p[k, :, c]) for c in range(3)], axis=1)
    move = (new - p).reshape(-1, 3)
    shift(piece, np.concatenate((move, move, move[ring])))
    print(f'DRAW BACK {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def go_with(w, name, cover, beside=(.012, .055), low=.97):
    """A panel that lies behind another one moves with it there, so that it does not come through it when the thigh lifts."""
    top, piece = w.named(cover)[0], w.named(name)[0]
    rows, cols = top.notes['grid'][:2]
    size = rows * cols
    back = top.v[size:2 * size]
    quad = g.grid_faces(rows, cols, 0)
    skin = g.Skin(back, np.concatenate((quad[:, :3], quad[:, [0, 2, 3]])), g.dense(top.w)[size:2 * size])
    co, n, _, d = skin.nearest(piece.v)
    off = np.linalg.norm(piece.v - co - n * g.dot(piece.v - co, n)[:, None], axis=1)
    share = g.step(beside[1], beside[0], off) * g.step(.06, .035, abs(d)) * g.step(low + .03, low - .03, piece.v[:, 2])
    piece.w = g.lerp(g.dense(piece.w), skin.weigh(piece.v), share[:, None])
    print(f'GO WITH {cover}: {int((share > .5).sum())} points of {name}', flush=True)


MIX = {'pelvis': .46, 'spine_01': .09, 'spine_02': .34, 'spine_03': .11}


def sling_loops(w, roll, sling, wide=.027, thick=.0036, cols=4):
    """Run both ends of the sling in behind the tool roll and hold the roll there in two loops of the same canvas.

    The ends stopped beside small rings that had sunk half into the roll, so nothing carried it. The rings go.
    """
    case, strap = w.named(roll)[0], w.named(sling)[0]
    ring = case.v[:len(case.v) // 16 * 16].reshape(-1, 16, 3)
    axis = ring.mean(axis=1)
    c, way = axis[len(axis) // 2], g.unit(axis[-1] - axis[0])
    p, rows, size = middle(strap, cols)
    out = np.array([-.6157, .7880, 0.])
    out = g.unit(out - way * g.dot(out, way))
    side = np.cross(out, way)
    place = lambda a, b, h: c + side * a + way * b + out * h
    old = p.mean(axis=1)
    # Way points in metres from the middle of the roll: to the side, along it, outwards.
    ends = {0: [(.0470, .160, -.0590), (.0400, .134, -.0540), (.0280, .114, -.0490), (.0110, .099, -.0430), (-.0060, .091, -.0390)],
            1: [(-.0820, -.090, -.0425), (-.0660, -.090, -.0350), (-.0480, -.0905, -.0335), (-.0300, -.0905, -.0335), (-.0100, -.0905, -.0340),
                (.0040, -.0905, -.0340)]}
    line = old.copy()
    keep = 30
    for end, spots in ends.items():
        spots = np.array([place(*q) for q in spots])
        a = line if end == 0 else line[::-1]
        near = int(np.linalg.norm(a[:keep] - spots[0], axis=1).argmin()) + 3
        whole = np.concatenate((spots[::-1], a[near:keep + 1]))
        s = g.lengths(whole)
        fine = np.linspace(0., s[-1], 400)
        curve = np.stack([np.interp(fine, s, whole[:, k]) for k in range(3)], axis=1)
        for _ in range(25):
            curve[1:-1] = .25 * curve[:-2] + .5 * curve[1:-1] + .25 * curve[2:]
        s = g.lengths(curve)
        made = np.stack([np.interp(np.linspace(0., s[-1], keep + 1), s, curve[:, k]) for k in range(3)], axis=1)
        a[:keep + 1] = made
        line = a if end == 0 else a[::-1]
    # The rows slid along the old line. Each takes the shape and the weights that the strap had at its new place.
    fine = np.linspace(0., rows - 1., 40 * rows)
    old_fine = np.stack([np.interp(fine, np.arange(rows), old[:, k]) for k in range(3)], axis=1)
    seat = fine[[np.linalg.norm(old_fine - q, axis=1).argmin() for q in line]]
    low = np.minimum(seat.astype(int), rows - 2)
    part = (seat - low)[:, None, None]
    slid = lambda q: g.lerp(q[low], q[low + 1], part)
    off = slid(p - old[:, None])
    across = g.unit(off[:, -1] - off[:, 0])
    own = slid(g.dense(strap.w)[:size].reshape(rows, cols, -1)).reshape(size, -1)
    # Under the roll it lies flat between the roll and the clothes.
    t = g.unit(np.gradient(line, axis=0))
    for end, face in ((0, g.unit(out + .55 * side)), (1, out)):
        rank = np.arange(rows) if end == 0 else np.arange(rows)[::-1]
        flat = g.unit(np.cross(face, t))
        flat *= np.sign(g.dot(flat, across))[:, None]
        across = g.unit(g.lerp(across, flat, g.step(24., 9., rank)[:, None]))
    across = g.unit(across - t * g.dot(across, t)[:, None])
    span = np.linalg.norm(p[:, -1] - p[:, 0], axis=1).mean()
    x = np.linspace(-.5, .5, cols)
    rank = np.minimum(np.arange(rows), np.arange(rows)[::-1])
    grid = line[:, None] + g.lerp(off, across[:, None] * (x * span)[None, :, None], g.step(24., 9., rank)[:, None, None])
    u = np.tile((x + .5) * span, (rows, 1))
    v = np.tile(g.lengths(grid.mean(axis=1))[:, None], (1, cols))
    deep = np.linalg.norm(strap.v[:size] - strap.v[size:2 * size], axis=1).mean()
    away = strap.v[:size].reshape(rows, cols, 3) - p
    made = g.sheet(sling, strap.tile, grid, u, v, np.ones((rows, cols, 4)), deep, wear=.45, out=away, kind='strap')
    strap.v, strap.faces, strap.uv, strap.near = made.v, made.faces, made.uv, made.near
    solid = g.dense(case.w)[:1]
    edge = made.notes['grid'][2]
    own = np.concatenate((own, own, own[edge]))
    order = np.concatenate((np.repeat(np.arange(rows), cols), np.repeat(np.arange(rows), cols), edge // cols))
    # The roll hangs between the hip and the back. The rig gives it this mix, and the ends of the strap go with it.
    mix = np.zeros((1, own.shape[1]), own.dtype)
    for name, much in MIX.items():
        mix[0, w.body.col[name]] = much
    hold = g.step(12., 2., np.minimum(order, rows - 1 - order))[:, None]
    strap.w = g.lerp(own, np.repeat(mix, len(own), axis=0), hold)
    # The two loops round the roll.
    turn = np.linspace(0., 2. * np.pi, 28, endpoint=False)
    y = np.linspace(-.5, .5, 4)
    tone = np.asarray(strap.dye)[:size].reshape(rows, cols, 4)[cols:-cols].mean(axis=(0, 1))
    for label, at in (('upper', .104), ('lower', -.0905)):
        b = np.linalg.norm(ring - axis[:, None], axis=2).mean(axis=1)
        radius = np.interp(at + y * wide, g.dot(axis - c, way), b) + .0008 + thick / 2.
        radius = np.maximum(radius, radius.mean())
        q = c + way * (at + y[:, None, None] * wide) + radius[:, None, None] * (np.cos(turn)[None, :, None] * out + np.sin(turn)[None, :, None] * side)
        dye = np.tile(tone, (4, 28, 1))
        dye[..., :3] *= (1. + .10 * np.sin(3. * turn + at * 40.) * np.cos(5. * turn))[None, :, None]
        loop = g.ring_sheet(f'{roll} loop {label}', strap.tile, q, dye, thick, wear=.45, kind='small')
        w.add(g.rigid(loop, solid[0]))
    w.pieces[:] = [q for q in w.pieces if not q.name.startswith(f'{roll} ring ')]
    print(f'SLING LOOPS: ends moved by at most {1000. * np.linalg.norm(line - old, axis=1).max():.0f} mm', flush=True)


def tails_go_with(w, names, covers, lift=.013, belt=(1.0, .985, .955, .915)):
    """Sash tails move with what they lie on, each row as one, and stand a little further out below the edge of the sash. The hide swells
    there when a thigh lifts, and came through the longer tail. belt: heights between which the lift comes and goes."""
    tri, base, cloth = [], 0, [w.named(q)[0] for q in covers]
    for q in cloth:
        tri.append(triangles(q) + base)
        base += len(q.v)
    skin = g.Skin(np.concatenate([q.v for q in cloth]), np.concatenate(tri), np.concatenate([g.dense(q.w) for q in cloth]))
    for name in names:
        tail = w.named(name)[0]
        rest = [q for q in w.pieces if q.name == f'{name} fray']
        rows, cols, ring = tail.notes['grid']
        size = rows * cols
        mid = tail.v[:size].reshape(rows, cols, 3).mean(axis=1)
        table = skin.weigh(tail.v[:size]).reshape(rows, cols, -1).mean(axis=1)
        for _ in range(3):
            q = np.pad(table, ((1, 1), (0, 0)), 'edge')
            table = .25 * q[:-2] + .5 * q[1:-1] + .25 * q[2:]
        table = table[np.argsort(-mid[:, 2], kind='stable')]
        high = np.sort(-mid[:, 2])
        out = g.unit((tail.v[:size] - tail.v[size:2 * size]).reshape(rows, cols, 3).mean(axis=(0, 1)) * [1., 1., 0.])
        for piece in [tail] + rest:
            at = -piece.v[:, 2]
            new = np.stack([np.interp(at, high, table[:, k]) for k in range(table.shape[1])], axis=1)
            piece.w = g.lerp(g.dense(piece.w), new, g.step(belt[0], belt[1], piece.v[:, 2])[:, None])
            z = piece.v[:, 2]
            shift(piece, out * (lift * g.step(belt[0] + .03, belt[2] + .02, z) * (.35 + .65 * g.step(belt[3] - .06, belt[3], z)))[:, None])
    print(f'TAILS GO WITH {", ".join(covers)}: {", ".join(names)}', flush=True)


def dress(w):
    close_under(w, 'Work jacket', 'Tool sling')
    draw_back(w, 'Jacket skirt left')
    one_fold(w, 'Hide apron', 'Jacket skirt left', 'Apron rivet')
    go_with(w, 'Jacket skirt left', 'Hide apron')
    sling_loops(w, 'Tool roll', 'Tool sling')
    tails_go_with(w, ('Slate knot tail 1', 'Slate knot tail 2'), ('Hide apron', 'Slate sash'))


OWN = {'calm_sash': calm_sash, 'drop_crumb': drop_crumb}
