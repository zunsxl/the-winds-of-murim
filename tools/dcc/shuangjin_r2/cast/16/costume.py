"""Steps of 16's own: where a fold of the mantle is pinched or bends sharply, its lining may not show through the cloth,
and the slit behind stays closed while the person stands."""
import numpy as np

import core
import costume_shell
import garment as g


def line_alike(w, name, at, reach=.050, pose='stance'):
    """Dye the lining of a cloth like its outside round one place, where a pinched fold shows a little of it as a dark spot.

    at: the place in the pose in which the cloth was draped. reach: metres, the colour fades back to the lining towards there.
    No point moves.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, _ = piece.notes['grid']
    size = rows * cols
    x = b.move(piece.v[:size], g.dense(piece.w)[:size], pose)
    k = g.step(reach, .6 * reach, np.linalg.norm(x - np.asarray(at), axis=1))[:, None]
    piece.dye[size:2 * size, :3] = g.lerp(piece.dye[size:2 * size, :3], piece.dye[:size, :3], k)
    print(f'LINE ALIKE {name}: {int((k > .5).sum())} points of the lining', flush=True)


def remember_hang(w, names, pose='stance'):
    """Keep how these panels hang in `pose`, before their weights change. hang_again() brings them back to it."""
    b = w.body
    w.hung = {p.name: b.move(p.v, g.dense(p.w), pose) for p in w.pieces if p.name.startswith(tuple(names))}


def hang_again(w, pose='stance'):
    """The panels of remember_hang() hang in `pose` as they did, with their new weights. A half that follows its own leg would
    leave a slit open there, because the person stands with one leg aside.
    """
    b = w.body
    for piece in w.pieces:
        if piece.name in w.hung:
            move = b.unpose(w.hung[piece.name], g.dense(piece.w), pose) - piece.v
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
            print(f'HANG AGAIN {piece.name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def draw_in(w, names, much, hem=(.03, .10)):
    """Let an inner layer lie `much` metres nearer to the body, so that it stays behind the coat in a long stride. Its hem stays
    where it is: hem gives the heights above it between which this begins.
    """
    for piece in w.pieces:
        if not piece.name.startswith(tuple(names)):
            continue
        z = piece.v[:, 2]
        way = g.unit((w.spine(z) - piece.v) * [1., 1., 0.])
        move = way * (much * g.step(z.min() + hem[0], z.min() + hem[1], z))[:, None]
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'DRAW IN {piece.name}: by {1000. * much:.0f} mm', flush=True)


def corners_back(w, names, much, low, reach=.10):
    """Draw the upper corners of an inner layer back from the slit, or they stand in the open slit when one half swings up.

    much: metres at its upper edge, from there this fades out down to the height `low`, and over `reach` metres along the cloth.
    """
    for name in names:
        piece = w.named(name)[0]
        rows, cols, ring = piece.notes['grid']
        size = rows * cols
        p = piece.v[:size].reshape(rows, cols, 3)
        end = 0 if abs(p[:, 0, 0]).mean() < abs(p[:, -1, 0]).mean() else -1
        side = np.sign(p[:, cols // 2, 0].mean())                  # 1 for the left half
        edge = p[:, end, 0][np.r_[np.arange(size), np.arange(size), ring] // cols]
        x, z = piece.v[:, 0], piece.v[:, 2]
        move = much * g.step(low, z.max() - .02, z) * np.clip(1. - abs(x - edge) / reach, 0., 1.)
        move = np.c_[side * move, np.zeros((len(move), 2))]
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'CORNERS BACK {name}: by at most {1000. * abs(move).max():.0f} mm', flush=True)


def over_boot(w, much, low, high):
    """Let the end of the trousers stand out over the edge of the old boot, on the outer side of each leg, where the boot is wider.

    much: metres, from `high` down to `low` it grows to that. On the inner side the leg stays slim, there one sees it in the open slit.
    """
    for side, sign in (('l', 1.), ('r', -1.)):
        piece = w.named('Trouser leg_' + side)[0]
        rows, cols, _ = piece.notes['ring']
        middle = piece.near[:rows * cols].reshape(rows, cols, 3).mean(axis=1)
        middle = middle[np.argsort(middle[:, 2])]

        def outward(p):
            out = p[:, :2] - np.stack([np.interp(p[:, 2], middle[:, 2], middle[:, k]) for k in (0, 1)], axis=1)
            out /= np.maximum(np.linalg.norm(out, axis=1), 1e-6)[:, None]
            size = much * g.step(high, low, p[:, 2]) * np.clip(.25 + 1.2 * sign * out[:, 0], 0., 1.)
            return np.c_[out * size[:, None], np.zeros(len(p))]

        move = outward(piece.near)
        piece.v, piece.near = piece.v + move, piece.near + move
        print(f'OVER BOOT {piece.name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def shift(w, names, at, reach, move):
    """Move one small place of some pieces together, so that their order stays, and let that fade out over `reach` metres: a corner
    of the coat under the belt, or a fold of the mantle back into the sleeve that it came through.
    at: its middle, move: [x, y, z] metres, both in the bind pose.
    """
    for piece in w.pieces:
        if piece.name.removesuffix(' fray') not in names:
            continue
        k = g.step(reach, .35 * reach, np.linalg.norm(piece.v - np.asarray(at), axis=1))[:, None]
        way = np.asarray(move, 'd')
        piece.v = piece.v + k * way
        if piece.near is not None:
            piece.near = piece.near + k * way
        print(f'SHIFT {piece.name}: {int((k > .5).sum())} points', flush=True)


def flatten_hip(w, at, reach, move):
    """Press the old sculpted fold under the coat at the right hip. Distances are in metres in the bind pose.

    The two sides of the fold have opposing normals. Move them together so its tip stays under the belt.
    """
    b = w.body
    weight = g.step(reach, .4 * reach, np.linalg.norm(b.v - at, axis=1))
    b.reshape(b.v + weight[:, None] * np.asarray(move))


def _finer(a, most):
    """Row or column numbers that halve every gap wider than `most` metres. a: metres along that way."""
    at = np.arange(len(a), dtype='d')
    return np.sort(np.r_[at, at[:-1][np.diff(a) > most] + .5])


def _pulled(x, s, every, depth, length, begin, seed):
    """Height of folds that run down from a line where cloth is held. x, s: metres along that line and below it."""
    rng = np.random.default_rng(seed)
    out = np.zeros(x.shape)
    at = x.min() + every * rng.uniform(.3, .7)
    while at < x.max():
        long, high, drift = rng.uniform(*length), depth * rng.uniform(.55, 1.), rng.uniform(-.09, .09)
        wide = every * rng.uniform(.22, .36) * (1. + 1.1 * np.clip(s / long, 0., 1.))
        off = x - at - drift * s
        wide = wide * np.where(off > 0., 1.25, .8)                 # one side of a fold is steeper
        ridge = high * np.exp(-np.abs(off / wide) ** 1.5) * g.step(begin - .012, begin + .025, s) * g.step(long, .30 * long, s)
        out = np.maximum(out, ridge) + .25 * np.minimum(out, ridge)
        at += every * rng.uniform(.65, 1.5)
    return out


def pulled_folds(w, names, depth=.010, every=.080, length=(.14, .32), begin=.02, seed=7, most=.013, thick=.003, hem=.001, side=.03, end=.09, slope=None, lap=.045):
    """Folds that start where a panel is held, under a belt or a rolled edge, and die out on the way down. They only stand
    outwards, so the room for the legs stays. Side edges and hem keep their line. Put it right after the panel's own step.

    depth and every: height and distance of the folds. length: shortest and longest. begin: metres hidden under the belt.
    most: longest side of a mesh cell afterwards. thick, hem: as in the panel's own row. side, end: metres from the edges and the hem
    in which the folds fade. lap: metres of every second panel, the first among them, that lie under its neighbours. No fold starts there.
    slope: how far out a panel may go per metre down, right below the belt. Without it a stiff panel stands off
    the waist like a shelf. The body under it has to give way afterwards: settle().
    """
    b = w.body
    for k, name in enumerate(names):
        piece = w.named(name)[0]
        rows, cols, _ = piece.notes['grid']
        size, cells = rows * cols, (rows - 1) * (cols - 1)
        uv = np.empty((size, 2))
        uv[piece.faces[:cells].ravel()] = piece.uv[:cells].reshape(-1, 2)
        old = piece.near[:size]
        grid = lambda a: a[:size].reshape(rows, cols, -1)
        p, uv, table = grid(old), uv.reshape(rows, cols, 2), g.dense(piece.w)
        far = lambda a, axis: np.r_[0., np.cumsum(np.linalg.norm(np.diff(a, axis=axis), axis=2).mean(axis=1 - axis))]
        r, c = _finer(far(p, 0), most), _finer(far(p, 1), most)
        take = lambda a: np.clip(g.resample(grid(a), r, c), 0., None)
        q, uv = g.resample(p, r, c), g.resample(uv, r, c)
        face, back, weights = take(piece.dye), take(piece.dye[size:]), take(table)
        weights = weights / weights.sum(axis=2, keepdims=True)
        n = g.normals(q)
        for _ in range(6):
            n[1:-1] = .25 * n[:-2] + .5 * n[1:-1] + .25 * n[2:]
            n[:, 1:-1] = .25 * n[:, :-2] + .5 * n[:, 1:-1] + .25 * n[:, 2:]
        n = g.unit(n) * np.sign(np.mean(g.dot(g.normals(p), piece.v[:size].reshape(p.shape) - p)))      # the way its face looks
        x, s = uv[..., 0], uv[..., 1] - uv[..., 1].min(axis=0)
        if slope:
            axis = w.spine(q[..., 2].ravel()).reshape(q.shape)
            way = (q - axis) * [1., 1., 0.]
            wide = np.linalg.norm(way, axis=2)
            held = wide[np.abs(s[:, len(c) // 2] - begin).argmin()]
            free, may = np.maximum(wide - held, 1e-6), slope * np.maximum(s - begin, 0.) + .001
            kept = np.where(s > begin, (free ** -3. + may ** -3.) ** (-1. / 3.), wide - held)
            q = q + way / np.maximum(wide, 1e-6)[..., None] * np.minimum(kept - (wide - held), 0.)[..., None]
        edge = np.minimum(x - x.min(axis=1, keepdims=True), x.max(axis=1, keepdims=True) - x)
        high = _pulled(x, s, every, depth, length, begin, seed + 10 * k) * g.step(0., side, edge - (lap if k % 2 == 0 else 0.)) * g.step(.02, end, s.max(axis=0) - s)
        q = q + n * high[..., None]
        new = g.spread(g.sheet(piece.name, piece.tile, q, uv[..., 0], uv[..., 1], face, thick, hem, lining=back, wear=0., out=n, kind=piece.kind), weights)
        for key in ('v', 'faces', 'uv', 'dye', 'w', 'near', 'notes'):
            setattr(piece, key, getattr(new, key))
        layer = [j for j, a in enumerate(b.layers) if a[0].shape == old.shape and abs(a[0] - old).max() < 5e-4]
        for j in layer:
            tight = b.layers[j][3]
            g.wear_layer(b, q, weights, tight)
            b.layers[j] = b.layers.pop()
        b.trees.clear()
        print(f'PULLED FOLDS {name}: {rows} x {cols} points to {len(r)} x {len(c)}, up to {1000. * high.max():.0f} mm, {len(layer)} layer', flush=True)


def lay_flat(w, name, at, reach, rounds, axes=(0, 1), pose='bind'):
    """Take a lump out of a panel that was draped over a bit of the old belt. Points move sideways only, so its edges stay at their
    height. at: the middle of the lump in the bind pose, reach: metres round it. The body under it has to give way afterwards: settle().
    axes: the ways in which points may move, 0 1 2 for x y z. pose: where it is smoothed, 'stance' for a fold that an arm pinches.
    """
    piece = w.named(name)[0]
    b, table = w.body, g.dense(piece.w)
    v, e = piece.v.copy(), g.edges_of(np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)[:, :3])
    k = g.step(reach, .45 * reach, np.linalg.norm(v - np.asarray(at), axis=1))
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)
    v = v if pose == 'bind' else b.move(v, table, pose)
    for _ in range(rounds):
        for c in axes:
            mean = (np.bincount(e[:, 0], v[e[:, 1], c], len(v)) + np.bincount(e[:, 1], v[e[:, 0], c], len(v))) / count
            v[:, c] += .6 * k * (mean - v[:, c])
    v = v if pose == 'bind' else b.unpose(v, table, pose)
    move = v - piece.v
    piece.v = v
    if piece.near is not None:
        piece.near = piece.near + move
    print(f'LAY FLAT {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def out_of_sleeve(w, name, on, gap=.009, rounds=400, pose='stance', side=0):
    """Take a mantle out of the sleeves that it was pinched into. Every patch of it that lies inside the garment `on`, and what
    comes out again beyond, is spanned anew between the cloth round it, as if it had been pulled free behind the arm.

    gap: metres between the sleeve and the cloth spanned anew. rounds: how smoothly the patch is spanned. side: 1 left, -1 right, 0 both.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size, table = rows * cols, g.dense(piece.w)
    p = b.move(piece.v, table, pose)
    mid = .5 * (p[:size] + p[size:2 * size])
    made = w.shells[on]
    skin = g.Skin(b.move(made['v'], made['w'], pose), made['tri'], made['w'])
    arm = skin.weigh(mid) @ (b.reach == 1.)
    far = skin.nearest(mid)[3]
    middle = b.move(b.joint('neck_01')[None], np.eye(len(b.names))[[b.col['neck_01']]], pose)[0, 0]
    bad = ((far < -.0005) & (far > -.07) & (arm > .3) & ((mid[:, 0] - middle) * side >= 0.)).reshape(rows, cols)
    bad[0] = False
    if not bad.any():
        print(f'OUT OF SLEEVE {name}: nothing', flush=True)
        return
    near = lambda m: np.max([np.pad(m, 1)[1 + i:rows + 1 + i, 1 + j:cols + 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
    # What is cut off from the held edge by such a patch has gone through the arm: it belongs to the patch.
    seen = np.zeros((rows, cols), bool)
    seen[0] = True
    while True:
        more = near(seen) & ~near(bad) | seen
        if (more == seen).all():
            break
        seen = more
    for _ in range(3):
        seen = ~near(~seen)
    free = ~seen
    free[0] = False
    # The weights are spanned as well. With a jump of the arm's share inside the patch the final weights would pull it back in.
    q = np.concatenate((mid, table[:size]), axis=1).reshape(rows, cols, -1)
    for _ in range(rounds):
        wide = np.pad(q, ((1, 1), (1, 1), (0, 0)), 'edge')
        q[free] = (.25 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]))[free]
    for _ in range(5):                                      # and it does not touch the sleeve, neither at the hem
        push = np.zeros_like(q[..., :3])
        _, n, _, d = skin.nearest(q[free][:, :3])
        push[free] = n * np.where(d > -.03, gap - d, 0.).clip(0.)[:, None]
        wide = np.pad(push, ((1, 1), (1, 1), (0, 0)), 'edge')
        soft = .25 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:])
        q[..., :3] += np.where(free[..., None], np.where(np.linalg.norm(push, axis=2, keepdims=True) > 0., push, .8 * soft), .5 * soft)
    q = q.reshape(size, -1)
    move, even = q[:, :3] - mid, q[:, 3:] / q[:, 3:].sum(axis=1, keepdims=True)
    p = p + np.concatenate((move, move, move[ring]))
    piece.w = np.concatenate((even, even, even[ring]))
    new = b.unpose(p, piece.w, pose)
    piece.near = piece.near + new - piece.v if piece.near is not None else None
    piece.v = new
    print(f'OUT OF SLEEVE {name}: {int(bad.sum())} of {size} points were inside, {int(free.sum())} spanned anew, by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def unpinch(w, name, on=None, sharp=80., spread=1, rounds=20, joints=3, gap=.005, elbow=.008, pose='stance', turns=8):
    """Open the places where a draped cloth is pinched or folded back over itself. Shape and weights are evened out together there,
    again and again, until no fold is sharper than `sharp` degrees from one cell to the next. Broad folds stay.

    on: the garment under it, which it clears by `gap` again afterwards, and by `elbow` more from the
    middle of the upper arm on. spread: rows and columns round a pinch that give way with it. joints: every point follows at most so many, which leaves
    room for a hanging bone.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size, table = rows * cols, g.dense(piece.w)
    p = b.move(piece.v, table, pose)
    mid = .5 * (p[:size] + p[size:2 * size])
    q = np.concatenate((mid, table[:size]), axis=1).reshape(rows, cols, -1)
    limit, count = np.cos(np.radians(sharp)), []
    for again in range(3 if on else 1):                       # pushing it off the garment below may pinch it anew
        for turn in range(turns + 1):
            a, c = q[1:, :-1, :3] - q[:-1, :-1, :3], q[:-1, 1:, :3] - q[:-1, :-1, :3]
            n = g.unit(np.cross(c, a))
            bad = np.zeros((rows, cols), bool)
            for i, j, k, m in ((0, 1, 0, 0), (1, 0, 0, 0)):
                x, y = np.nonzero(g.dot(n[:rows - 1 - i, :cols - 1 - j], n[i:, j:]) < limit)
                for u, v in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    bad[x + u, y + v] = bad[x + u + i, y + v + j] = True
            bad[0] = False
            count.append(int(bad.sum()))
            if not bad.any() or turn == turns:
                break
            k = bad.astype('d')
            for _ in range(spread + turn // 2):
                wide = np.pad(k, 1)
                k = np.maximum(k, .8 * np.max([wide[:-2, 1:-1], wide[2:, 1:-1], wide[1:-1, :-2], wide[1:-1, 2:]], axis=0))
            k[0] = 0.
            for _ in range(rounds):
                wide = np.pad(q, ((1, 1), (1, 1), (0, 0)), 'edge')
                q = q + (.8 * k)[..., None] * (.25 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]) - q)
        q = q.reshape(size, -1)
        if on and again < 2:                                  # the last word has the opening
            made = w.shells[on]
            skin = g.Skin(b.move(made['v'], made['w'], pose), made['tri'])
            need = gap + elbow * g.step(.10, .18, costume_shell._arm(w, .5 * (piece.v[:size] + piece.v[size:2 * size]))[0])
            for _ in range(4):
                _, n, _, d = skin.nearest(q[:, :3])
                lost = (d > -.03) & (d < need)
                push = np.pad((n * np.where(lost, need - d, 0.)[:, None]).reshape(rows, cols, 3), ((1, 1), (1, 1), (0, 0)), 'edge')
                soft = .25 * (push[:-2, 1:-1] + push[2:, 1:-1] + push[1:-1, :-2] + push[1:-1, 2:])
                q[:, :3] += np.where(lost[:, None], push[1:-1, 1:-1].reshape(-1, 3), .7 * soft.reshape(-1, 3))
        q = q.reshape(rows, cols, -1)
    q = q.reshape(size, -1)
    ids, share = g.limit(q[:, 3:], joints)
    even = np.zeros((size, table.shape[1]))
    np.put_along_axis(even, ids, share / 1024., axis=1)
    move = q[:, :3] - mid
    piece.w = np.concatenate((even, even, even[ring]))
    after = b.unpose(p + np.concatenate((move, move, move[ring])), piece.w, pose)
    piece.near = piece.near + after - piece.v if piece.near is not None else None
    piece.v = after
    print(f'UNPINCH {name}: sharp points {count}, moved by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def throat_cloth(w, name, across, high, gap=.0025, colour='857B66', tile='Linen', step=.0035, thick=.0012, seed=122):
    """A small piece of the under-shirt over the lump of the old collar at the throat. Its points belong to the head and cannot move.

    across: [from, to] x, high: [from, to] height, both in the bind pose. gap: metres in front of what lies there.
    """
    b = w.body
    x, z = (np.linspace(q[0], q[1], int(round(abs(q[1] - q[0]) / step)) + 1) for q in (across, high[::-1]))
    v = b.v[np.unique(b.tri[~b.gone])]
    v = v[(v[:, 0] > x[0] - .02) & (v[:, 0] < x[-1] + .02) & (v[:, 2] > z[-1] - .015) & (v[:, 2] < z[0] + .004) & (v[:, 1] < v[:, 1].min() + .09)]
    y = np.array([[v[np.hypot(v[:, 0] - i, v[:, 2] - k) < .0055, 1].min(initial=9.) for i in x] for k in z])
    good = y < 8.
    for row, ok in zip(y, good):
        row[~ok] = np.interp(x[~ok], x[ok], row[ok]) if ok.any() else np.nan
    keep = np.isfinite(y).all(axis=1)
    y, z = y[keep], z[keep]
    for _ in range(6):                                                  # even cloth, never behind the lump
        wide = np.pad(y, 1, 'edge')
        y = np.minimum(y, .25 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]))
    p = np.stack((np.tile(x, (len(z), 1)), y - gap, np.tile(z[:, None], (1, len(x)))), axis=-1)
    u, v_ = np.tile(x - x[0], (len(z), 1)), np.tile((z[0] - z)[:, None], (1, len(x)))
    piece = g.sheet(name, tile, p, u, v_, g.paint(p, colour, seed), thick, .0, wear=.1, out=p.mean(axis=(0, 1)) + (0., .2, 0.))
    skin = b.tree(b.sound())
    w.add(g.spread(piece, skin.weigh(p.reshape(-1, 3))))
    print(f'THROAT CLOTH {name}: {len(z)} x {len(x)} points', flush=True)


def keep_under(w, under, over, gap=.004, pose='stance'):
    """Where two panels overlap, the lower one stays inside the upper one. It gives way level and inwards, its neighbours with it.

    under, over: one panel each. gap: metres between the middle of the upper cloth and the outer face of the lower one.
    """
    b, low, top = w.body, w.named(under)[0], w.named(over)[0]
    rows, cols, ring = low.notes['grid']
    size, table = rows * cols, g.dense(low.w)
    p = b.move(low.v, table, pose)
    r, c, _ = top.notes['grid']
    t = b.move(top.v, g.dense(top.w), pose)
    quads = g.grid_faces(r, c)
    skin = g.Skin(.5 * (t[:r * c] + t[r * c:2 * r * c]), np.concatenate((quads[:, :3], quads[:, [0, 2, 3]])))
    hip = b.move(b.joint('pelvis')[None], np.eye(len(b.names))[[b.col['pelvis']]], pose)[0]
    out = g.unit((p[:size] - hip) * [1., 1., 0.])
    hit = skin.ray(p[:size] + out * .06, -out, .12)[0]
    much = np.nan_to_num(g.dot(p[:size] - hit, out) + gap).clip(0., .05).reshape(rows, cols)
    for _ in range(4):
        wide = np.pad(much, 1, 'edge')
        much = np.maximum(much, .8 * np.max([wide[:-2, 1:-1], wide[2:, 1:-1], wide[1:-1, :-2], wide[1:-1, 2:]], axis=0))
    move = -out * much.reshape(-1, 1)
    new = b.unpose(p + np.concatenate((move, move, move[ring])), table, pose)
    low.near = low.near + new - low.v if low.near is not None else None
    low.v = new
    print(f'KEEP UNDER {under}: {int((much > 1e-4).sum())} points give way to {over}, by at most {1000. * much.max():.0f} mm', flush=True)


def rope_out(w, name, on, gap=.0012, sides=8, pose='stance'):
    """Carry a finished cord round the outside of the panels it would dive into. Its ring of points moves as a whole, level and
    outwards, and its neighbours give way with it. Every cord of this name is carried. sides: points round it. on: the panels. gap: metres between cord and cloth.
    """
    b = w.body
    made = [w.named(n)[0] for n in on]
    size = [int(np.prod(q.notes['grid'][:2])) for q in made]
    face = [b.move(q.v[:k], g.dense(q.w)[:k], pose) for q, k in zip(made, size)]
    quads = np.concatenate([g.grid_faces(*q.notes['grid'][:2]) + n for q, n in zip(made, np.cumsum([0] + size))])
    skin = g.Skin(np.concatenate(face), np.concatenate((quads[:, :3], quads[:, [0, 2, 3]])))
    hip = b.move(b.joint('pelvis')[None], np.eye(len(b.names))[[b.col['pelvis']]], pose)[0]
    for piece in w.named(name):
        table, count = g.dense(piece.w), (len(piece.v) - 2) // sides
        p = b.move(piece.v, table, pose)
        ring = p[:count * sides].reshape(count, sides, 3)
        line = ring.mean(axis=1)
        thick = np.linalg.norm(ring - line[:, None], axis=2).mean()
        out = g.unit((line - hip) * [1., 1., 0.])
        hit = skin.ray(line + out * .15, -out, .25)[0]
        much = np.clip(np.nan_to_num(g.dot(hit - line, out) + thick + gap), 0., .08)
        for _ in range(3):
            wide = np.pad(much, 1, 'edge')
            much = np.maximum(much, .75 * np.maximum(wide[:-2], wide[2:]))
        move = np.concatenate((np.repeat(out * much[:, None], sides, axis=0), (out * much[:, None])[[0, -1]]))
        piece.v = b.unpose(p + move, table, pose)
        print(f'ROPE OUT {name}: {int((much > 1e-4).sum())} of {count} rings, by at most {1000. * much.max():.0f} mm', flush=True)


def calm_hem(w, names, top, low, passes=18, alike=.75, sewn=()):
    """Let the waves of a skirt run out towards its hem, and dye its inside there like the outside. In the walk one looks into the panel
    whose leg goes back, edge-on, and saw a black zigzag with threads.

    top, low: heights in the bind pose between which this sets in. passes: how smooth the hem gets. alike: share of the outer dye.
    The threads go along with the cloth that they hang on, and so do the pieces `sewn` on it, such as a patch.
    """
    for name in names:
        piece = w.named(name)[0]
        rows, cols, ring = piece.notes['grid']
        size = rows * cols
        p = .5 * (piece.v[:size] + piece.v[size:2 * size]).reshape(rows, cols, 3)
        q = p.copy()
        for _ in range(passes):
            q[:, 1:-1] = .25 * q[:, :-2] + .5 * q[:, 1:-1] + .25 * q[:, 2:]
        k = g.step(top, low, p[..., 2])[..., None]
        move = (k * (q - p) * [1., 1., .5]).reshape(-1, 3)
        piece.dye[size:2 * size, :3] = g.lerp(piece.dye[size:2 * size, :3], piece.dye[:size, :3], alike * k.reshape(-1, 1))
        flat = p.reshape(-1, 3)
        for on in [f for f in w.pieces if f.name == name + ' fray' or f.name in sewn]:
            far = np.linalg.norm(on.v[:, None] - flat[None], axis=2)
            near = np.argpartition(far, 4, axis=1)[:, :4]
            share = 1. / (np.take_along_axis(far, near, axis=1) + 1e-4) * (far.min(axis=1) < .030)[:, None]
            go = (move[near] * share[:, :, None]).sum(axis=1) / np.maximum(share.sum(axis=1), 1e-9)[:, None]
            on.v = on.v + go
            if on.near is not None and len(on.near) == len(go):
                on.near = on.near + go
        all_ = np.concatenate((move, move, move[ring]))
        piece.v = piece.v + all_
        if piece.near is not None:
            piece.near = piece.near + all_
        print(f'CALM HEM {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def lie_off(w, names, on, off=.007, pose='stance'):
    """Hang loose ends of a scarf `off` metres in front of the cloth `on`, each row of points as a whole, so that the cloth does not come
    through them when it stretches in the walk. rig.json gives them the weights of that cloth, see "tails".
    """
    b, cloth = w.body, w.named(on)[0]
    t = np.where(cloth.faces < 0, cloth.faces[:, :1], cloth.faces)
    skin = g.Skin(b.move(cloth.v, g.dense(cloth.w), pose), np.concatenate((t[:, :3], t[:, [0, 2, 3]])))
    for name in names:
        piece = w.named(name)[0]
        table = g.dense(piece.w)
        p = b.move(piece.v, table, pose)
        co, n, _, d = skin.nearest(p)
        beside = np.linalg.norm(p - co - n * g.dot(p - co, n)[:, None], axis=1) > .004
        need = np.where(beside | (d < -.02), 0., np.maximum(off - d, 0.))
        level = np.arange(p[:, 2].min(), p[:, 2].max() + .01, .008)
        out = np.array([need[abs(p[:, 2] - z) < .012].max(initial=0.) for z in level])
        for _ in range(4):
            wide = np.pad(out, 1, 'edge')
            out = np.maximum(out, .5 * (wide[:-2] + wide[2:]))
        way = g.unit(n[~beside].mean(axis=0) * [1., 1., 0.])
        much = np.interp(p[:, 2], level, out)
        for q, by in [(piece, much)] + [(f, None) for f in w.pieces if f.name == name + ' fray']:
            tab = g.dense(q.w)
            x = b.move(q.v, tab, pose)
            by = np.interp(x[:, 2], level, out) if by is None else by
            v = b.unpose(x + way * by[:, None], tab, pose)
            q.near = q.near + v - q.v if q.near is not None and len(q.near) == len(v) else q.near
            q.v = v
        print(f'LIE OFF {name}: by at most {1000. * out.max():.0f} mm', flush=True)


def _over_belt(line, belt, radius, behind=.030):
    """The line of a sling led up over the upper edge of a belt and down behind it. line: its middle, from the belt on. belt: points of the
    belt, bind pose."""
    first = line[0]
    near = belt[np.linalg.norm((belt - first)[:, :2], axis=1) < .030]
    top, middle = near[:, 2].max(), belt.mean(axis=0)
    out = g.unit((first - middle) * [1., 1., 0.])
    reach = (near - middle) @ out
    face, back = reach.max(), reach.min()
    at = lambda far, z: middle * [1., 1., 0.] + out * far + (first - middle) * [1., 1., 0.] - out * ((first - middle) @ out) + [0., 0., z]
    lead = np.array([at(back - radius, top - behind), at(back - radius, top - .3 * behind), at(back - .5 * radius, top + .7 * radius),
                     at(.5 * (face + back), top + 1.25 * radius), at(face + .6 * radius, top + .5 * radius), at(face + 1.1 * radius, top - radius)])
    return np.concatenate((lead, line[1:]))


def round_belt(w, names, belt, radius=.0052, tile='Leather', colour='35271D', sides=8, seed=73):
    """Lead the upper ends of slings over the edge of the belt and down behind it. They ended as cut stumps on its face."""
    ring = w.named(belt)[0].v
    for name in names:
        piece = w.named(name)[0]
        count = (len(piece.v) - 2) // sides
        line = piece.v[:count * sides].reshape(count, sides, 3).mean(axis=1)
        table = g.dense(piece.w)[:count * sides:sides]
        new = _over_belt(line, ring, radius)
        run = g.lengths(new)
        at = np.linspace(0., run[-1], int(run[-1] / .007) + 1)
        path = np.stack([np.interp(at, run, new[:, c]) for c in range(3)], axis=1)
        for _ in range(2):
            path[1:-1] = .25 * path[:-2] + .5 * path[1:-1] + .25 * path[2:]
        made = g.tube(name, tile, path, radius, colour, sides, seed=seed, kind=piece.kind)
        by = np.array([np.linalg.norm(line - q, axis=1).argmin() for q in path])
        made.w = np.concatenate((np.repeat(table[by], sides, axis=0), table[by[:1]], table[by[-1:]]))
        w.pieces = [made if q is piece else q for q in w.pieces]
        print(f'ROUND BELT {name}: {len(path)} rings', flush=True)


def _to_eye(silk, eye, sides=6):
    """The strands of a tassel cord with their upper end in the eye at the pommel. Each is a row of rings, the stub at the top first."""
    out = silk.copy()
    c = eye.mean(axis=0)
    for strand in np.split(np.arange(len(silk)), 2):
        ring = silk[strand].reshape(-1, sides, 3)
        at = ring.mean(axis=1)
        new = at.copy()
        new[1], new[0] = at[0] + [.001, -.003, .004], c + [-.002, 0., -.003]
        for k in (0, 1):
            a, b = g.unit(at[k] - at[k + 1]), g.unit(new[k] - new[k + 1])
            axis, cos = np.cross(a, b), a @ b
            turn = np.array([[0., -axis[2], axis[1]], [axis[2], 0., -axis[0]], [-axis[1], axis[0], 0.]])
            ring[k] = (ring[k] - at[k]) @ (np.eye(3) + turn + turn @ turn / (1. + cos)).T + new[k]
        out[strand] = ring.reshape(-1, 3)
    return out


def tassel_cord(w, silk, eye):
    """Tie the cord of a sword's tassel to the eye at its pommel. It ended as a free stub beside the grip. It stays part of the sword."""
    import strip
    gear = w.ctx.gear
    v = core.vertices(gear)
    pick = {q: strip.pick(w.ctx, [q]) for q in (silk, eye)}
    v[pick[silk]] = _to_eye(v[pick[silk]], v[pick[eye]])
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'TASSEL CORD {silk}: led to {eye}', flush=True)


def tuck_top(w, names, sash, deep=.07, slope=.60, inside=.003, seen=.020):
    """Bring the upper edge of skirt panels in under the sash, where it stood out beyond it like a shelf. deep: metres below the lower edge
    of the sash in which this fades. slope: metres that a panel may go outwards per metre down. inside: metres behind the sash's outer side.
    """
    b = w.body
    c = b.joint('pelvis') * [1., 1., 0.]
    band = w.named(sash)[0].v - c
    turn = lambda q: np.arctan2(q[:, 0], -q[:, 1])
    far = lambda q: np.hypot(q[:, 0], q[:, 1])
    at = np.linspace(-np.pi, np.pi, 121)
    edge, rim = [], []
    for a in at:                                                              # lower edge of the sash and its reach there, all round
        near = np.abs((turn(band) - a + np.pi) % (2. * np.pi) - np.pi) < .09
        low = np.percentile(band[near, 2], 3.)
        edge.append(low)
        rim.append(np.percentile(far(band[near & (band[:, 2] < low + seen)]), 85.))
    smooth = lambda e: np.convolve(np.pad(e[:-1], 6, 'wrap'), np.ones(7) / 7., 'same')[6:-6]
    edge, rim = (np.r_[e, e[0]] for e in (smooth(np.array(edge)), smooth(np.array(rim))))
    for name in names:
        piece = w.named(name)[0]
        rows, cols, ring = piece.notes['grid']
        size = rows * cols
        q = .5 * (piece.v[:size] + piece.v[size:2 * size]) - c
        a, r = turn(q), far(q)
        down = np.interp(a, at, edge) - q[:, 2]
        may = np.interp(a, at, rim) - inside + slope * np.maximum(down, 0.)
        less = np.maximum(r - may, 0.) * g.step(deep, .4 * deep, down)
        less = less.reshape(rows, cols)
        for _ in range(3):
            wide = np.pad(less, 1, 'edge')
            less = .5 * less + .125 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:])
        move = -q * [1., 1., 0.] / np.maximum(r, 1e-6)[:, None] * less.reshape(-1, 1)
        move = np.concatenate((move, move, move[ring]))
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'TUCK TOP {name}: by at most {1000. * less.max():.0f} mm', flush=True)


def edge_in(w, name, on, side, high, over=.010, gap=.0035):
    """Lay a part of a crossed collar anew where it swings back from the linen beside it: its inner edge runs straight there, `over`
    metres further in at the middle, and its rows lie evenly. The outer edge keeps its line.

    on: the pieces that it lies on. side: 1 left, -1 right. high: [from, to] height of the inner edge in the bind pose. gap: metres
    in front of the linen.
    """
    piece = w.named(name)[0]
    rows, columns, ring = piece.notes['grid']
    size = rows * columns
    if len(piece.v) != 2 * size + len(ring):
        print(f'EDGE IN {name}: {len(piece.v)} points are no grid of {rows} x {columns} with a back, it stays as it is', flush=True)
        return
    p = piece.v[:size].reshape(rows, columns, 3)
    edge = 0 if (side * (p[:, 0, 0] - p[:, -1, 0]) * (p[:, 0, 0] * side > .03)).sum() < 0. else columns - 1
    line = p[:, edge]
    some = np.flatnonzero((line[:, 0] * side > 0.) & (line[:, 1] < 0.) & (line[:, 2] > high[0]) & (line[:, 2] < high[1]))
    if len(some) < 3:
        print(f'EDGE IN {name}: no edge between these heights, it stays as it is', flush=True)
        return
    a, b = some[0], some[-1]
    t = np.linspace(0., 1., b - a + 1)
    new = p.copy()
    for c in range(columns):                                               # the same rows at even steps
        run = g.lengths(p[a:b + 1, c])
        new[a:b + 1, c] = np.stack([np.interp(t * run[-1], run, p[a:b + 1, c, k]) for k in range(3)], axis=1)
    goal = g.lerp(line[a], line[b], t[:, None])
    goal[:, 1] = new[a:b + 1, edge, 1]
    goal[:, 0] -= side * over * np.sin(np.pi * t) ** 2
    share = np.abs(np.arange(columns) - (columns - 1 - edge)) / (columns - 1.)
    new[a:b + 1] += share[None, :, None] * (goal - new[a:b + 1, edge])[:, None]
    below = np.concatenate([q.v for q in w.named(on)])
    lift = np.zeros((rows, columns))
    for i in range(a, b + 1):
        for c in range(columns):
            close = np.hypot(below[:, 0] - new[i, c, 0], below[:, 2] - new[i, c, 2]) < .009
            lift[i, c] = max(new[i, c, 1] - below[close & (below[:, 1] < 0.), 1].min(initial=9.) + gap, 0.)
    wide = np.pad(lift, ((2, 2), (0, 0)))
    lift = np.max([wide[k:k + rows] for k in range(5)], axis=0)
    for _ in range(3):
        wide = np.pad(lift, ((1, 1), (0, 0)))
        lift = .25 * wide[:-2] + .5 * lift + .25 * wide[2:]
    new[..., 1] -= lift
    move = (new - p).reshape(-1, 3)
    move = np.concatenate((move, move, move[ring]))
    piece.v = piece.v + move
    if piece.near is not None and len(piece.near) == len(move):
        piece.near = piece.near + move
    print(f'EDGE IN {name}: rows {a} to {b}, by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def lower_tops(w, name, top):
    """Bend the pleated corners of a tail that stand above its knot down to the height `top`, bind pose."""
    for piece in w.pieces:
        if piece.name.startswith(name):
            high = piece.v[:, 2] > top
            piece.v[high, 2] = top - .1 * (piece.v[high, 2] - top)
            print(f'LOWER TOPS {piece.name}: {int(high.sum())} points', flush=True)


def gather_tails(w, name):
    """Gather the two tails in the loop at the nape. Ease each pleat into the hanging cloth before turning its hem."""
    knot = w.named(name)[0]
    middle = knot.v.mean(axis=0)
    # The rig hangs both tails from spine_05. Seat the loop with them as the head turns.
    g.rigid(knot, np.eye(len(w.body.names))[w.body.col['spine_05']])
    for k in range(2):
        piece = w.named(f'{name} tail {k + 1}')[0]
        rows, cols, _ = piece.notes['grid']
        size = rows * cols
        uv = np.empty((len(piece.v), 2))
        uv[piece.faces] = piece.uv
        u, v = uv[:size].reshape(rows, cols, 2).transpose(2, 0, 1)
        p = piece.near[:size].reshape(rows, cols, 3).copy()
        # The first two pinned rows fan out into a free row about seven centimetres down.
        end = 5
        t = (v[:end] - v[0]) / (v[end] - v[0])
        across = .5 - (u[0] - u[0, 0]) / np.ptp(u[0])
        root = middle + np.stack((.014 * across, .0017 * np.cos(2. * np.pi * across), np.zeros(cols)), axis=1)
        root += [.002 * k, .003 - .009 * k, -.006 - .003 * k]
        p[:end] = g.lerp(root, p[end], t[..., None])
        p[:end, :, 0] += .006 * np.sin(t * np.pi) * across
        p[:end, :, 1] = g.lerp(root[:, 1], p[end, :, 1], 1. - (1. - t) ** 3)
        p[:end, :, 1] += .006 * np.sin(t * np.pi)
        if k == 0:
            p[:, :, 1] += .007 * g.step(.15, .09, v) * g.step(.025, .055, v)
        hem = g.sheet(piece.name, piece.tile, p, u, v, piece.dye[:size], hem=.0008, out=[0., 1., 0.])
        piece.v, piece.faces, piece.near, piece.uv = hem.v, hem.faces, hem.near, hem.uv


def lap_under(w, name, under, pose='stance'):
    """Bring the place where the weave of a wound cloth ends and begins again under the knot. It stood open beside it, as a straight
    edge between a light and a dark patch. Only the weave moves."""
    b, piece, knot = w.body, w.named(name)[0], w.named(under)[0]
    rows, cols, _ = piece.notes['ring']
    size = rows * cols
    p = b.move(piece.v[:size], g.dense(piece.w)[:size], pose).reshape(rows, cols, 3).mean(axis=0)
    at = b.move(knot.v, g.dense(knot.w), pose).mean(axis=0)
    first = int(np.argmin(np.linalg.norm(p - at, axis=1)))
    cell = np.arange(len(piece.faces)) % cols
    piece.uv[cell < first, :, 0] += piece.uv[..., 0].max() - piece.uv[..., 0].min()
    print(f'LAP {name}: at column {first} of {cols}, {1000. * np.linalg.norm(p[first] - at):.0f} mm from {under}', flush=True)


def even_scarf(w, name, columns, passes=14, sink=0., lift=.004, pose='stance'):
    """Take the corners out of a wound cloth: its middle line runs round the neck in one curve, and its folds go along.

    columns: its points round the neck. passes: how far the curve is evened. sink: how far a place may come down at most.
    lift: metres by which it rises where it moves most, so that it stays on what it lies on.
    """
    b, piece = w.body, w.named(name)[0]
    table, rows = g.dense(piece.w), len(piece.v) // columns
    p = b.move(piece.v[:rows * columns], table[:rows * columns], pose).reshape(rows, columns, 3)
    line = p[:-1].mean(axis=0)
    new = line.copy()
    for _ in range(passes):
        new = .5 * new + .25 * (np.roll(new, 1, 0) + np.roll(new, -1, 0))
    move = new - line
    move[:, 2] = np.maximum(move[:, 2], -sink) + lift * g.step(0., .006, np.linalg.norm(move[:, :2], axis=1))
    p = p + move[None]
    was = piece.v.copy()
    piece.v[:rows * columns] = b.unpose(p.reshape(-1, 3), table[:rows * columns], pose)
    if piece.near is not None and len(piece.near) == len(was):
        piece.near = piece.near + piece.v - was
    print(f'EVEN SCARF {name}: {rows} x {columns}, by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def edge_back(w, name, much, high, low=0., reach=.08, fade=.06):
    """Draw the edge of a panel at the slit back from the middle, over `reach` metres along the cloth, where a corner of it would lie on
    a panel that has to stay outside.

    much: metres, between the heights `low` and `high` of the bind pose, fading out over `fade` metres above and below.
    """
    piece = w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size = rows * cols
    p = .5 * (piece.v[:size] + piece.v[size:2 * size]).reshape(rows, cols, 3)
    end, on = (0, 1) if abs(p[:, 0, 0]).mean() < abs(p[:, -1, 0]).mean() else (-1, -2)
    long = np.linalg.norm(np.diff(p, axis=1), axis=2)
    along = np.c_[np.zeros(rows), np.cumsum(long, axis=1)] if end == 0 else np.c_[np.cumsum(long[:, ::-1], axis=1)[:, ::-1], np.zeros(rows)]
    way = np.empty_like(p)
    way[:, 1:-1], way[:, 0], way[:, -1] = p[:, 2:] - p[:, :-2], p[:, 1] - p[:, 0], p[:, -1] - p[:, -2]
    way = g.unit(way * [1., 1., 0.]) * (1. if on == 1 else -1.)
    k = g.step(high + fade, high, p[..., 2]) * g.step(low - fade, low, p[..., 2]) * (1. - g.step(0., reach, along))
    move = (much * k[..., None] * way).reshape(-1, 3)
    move = np.concatenate((move, move, move[ring]))
    piece.v = piece.v + move
    if piece.near is not None:
        piece.near = piece.near + move
    print(f'EDGE BACK {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def _gear(w, names, pose):
    """Points of these pieces of gear as they hang in a pose, and their triangles."""
    import rig_skin
    import strip
    gear, pick = w.ctx.gear, strip.pick(w.ctx, names)
    tri = rig_skin.triangles(gear)
    return w.body.move(core.vertices(gear), g.weights_of(gear, w.body.names), pose), tri[pick[tri].all(axis=1)]


def beside_gear(w, names, gear, gap=.005, spread=.04, pose='stance'):
    """Let a coat give way inwards to the scabbard that lies on it, so that the scabbard is free along its whole length.

    gear: its pieces. gap: metres of air behind it. spread: metres over which the cloth runs back to its old place.
    """
    b = w.body
    v, tri = _gear(w, gear, pose)
    skin = g.Skin(v, tri)
    hip = b.move(b.joint('pelvis')[None], np.eye(len(b.names))[[b.col['pelvis']]], pose)[0]
    for name in names:
        piece = w.named(name)[0]
        rows, cols, ring = piece.notes['grid']
        size, table = rows * cols, g.dense(piece.w)
        p = b.move(piece.v, table, pose)
        out = g.unit((p[:size] - hip) * [1., 1., 0.])
        hit = skin.ray(p[:size] - out * .10, out, .16)[0]
        need = np.nan_to_num(g.dot(p[:size] - hit, out) + gap).clip(0., .05)
        on = np.flatnonzero(need > 0.)
        if not len(on):
            continue
        much = np.zeros(size)
        for i in on:
            far = np.linalg.norm(p[:size] - p[i], axis=1)
            much = np.maximum(much, need[i] * np.cos(.5 * np.pi * (far / spread).clip(0., 1.)) ** 2)
        for _ in range(3):
            wide = np.pad(much.reshape(rows, cols), 1, 'edge')
            much = np.maximum(need, (.5 * wide[1:-1, 1:-1] + .125 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:])).ravel())
        move = -out * much[:, None]
        new = b.unpose(p + np.concatenate((move, move, move[ring])), table, pose)
        piece.near = piece.near + new - piece.v if piece.near is not None else None
        piece.v = new
        print(f'BESIDE GEAR {name}: {len(on)} points give way, by at most {1000. * much.max():.0f} mm', flush=True)


def dye_like(w, names, like, low, high):
    """Dye the upper end of the trousers like the coat over them, from `low` up to `high` in the bind pose. Where the two fronts of the
    coat meet edge to edge one looks through to it from the side.
    """
    coat = w.named(like)[0]
    colour = coat.dye[:int(np.prod(coat.notes['grid'][:2])), :3].mean(axis=0)
    for name in names:
        piece = w.named(name)[0]
        k = g.step(low, high, piece.v[:, 2])[:, None]
        piece.dye[:, :3] = g.lerp(piece.dye[:, :3], colour, k)
        print(f'DYE LIKE {name}: {int((k > .5).sum())} points like {like}', flush=True)


OWN = {'edge_back': edge_back, 'beside_gear': beside_gear, 'dye_like': dye_like, 'tuck_top': tuck_top, 'lie_off': lie_off, 'round_belt': round_belt, 'tassel_cord': tassel_cord, 'calm_hem': calm_hem, 'edge_in': edge_in, 'lay_flat': lay_flat, 'keep_under': keep_under, 'throat_cloth': throat_cloth, 'unpinch': unpinch, 'out_of_sleeve': out_of_sleeve, 'rope_out': rope_out, 'lower_tops': lower_tops, 'gather_tails': gather_tails, 'lap_under': lap_under, 'even_scarf': even_scarf, 'pulled_folds': pulled_folds, 'shift': shift, 'flatten_hip': flatten_hip, 'over_boot': over_boot, 'line_alike': line_alike, 'remember_hang': remember_hang, 'hang_again': hang_again, 'draw_in': draw_in, 'corners_back': corners_back}
