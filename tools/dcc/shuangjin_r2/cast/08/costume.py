"""The cook's folded towel and the back of his padded jacket, steps only he needs."""
import numpy as np

import garment as g


def towel(w, name, points, wide=.112, over=.62, thick=.0026, gap=.006, colour='94896F', band='7A6048', seed=44, spacing=.012):
    """A cloth folded once along its length and thrown over a shoulder. Its two layers end unevenly.

    points: way points from the front end to the back end. wide: its width when folded. over: how much of it the upper
    layer covers. band: colour of the two woven stripes near its ends.
    """
    b = w.body
    skin = b.outer('all')
    path = g.taut([w.spot(q) for q in points], skin, gap, spacing, 200)
    run = g.lengths(path)
    n = skin.nearest(path)[1]
    for _ in range(14):
        n[1:-1] = .25 * n[:-2] + .5 * n[1:-1] + .25 * n[2:]
    n = g.unit(n)
    side = g.unit(np.cross(g.unit(np.gradient(path, axis=0)), n))
    # Across the cloth: the lower layer, a soft round fold, and the upper layer that comes back over it.
    low, turn, up = np.linspace(-.5, .46, 9), np.linspace(-.5 * np.pi, .5 * np.pi, 5)[1:-1], np.linspace(.46, .5 - over, 7)
    x = np.r_[low, .46 + .035 * np.cos(turn), up] * wide
    h = np.r_[np.zeros(9), .0045 + .0045 * np.sin(turn), np.full(7, .0090)]
    cols, rows = len(x), len(path) + 3
    upper = np.r_[np.zeros(9), np.linspace(.2, .8, 3), np.ones(7)]
    flat = np.r_[0., np.cumsum(np.hypot(np.diff(x), np.diff(h)))]
    # Every thread ends somewhere else: the ends hang at a slant, and the upper layer is a little shorter.
    front = .016 * np.sin(1.7 * x / wide * np.pi + seed) + .022 * x / wide + .028 * upper + .004 * g.noise(np.c_[x, x * 0.], .02, seed)
    back = .014 * np.sin(1.3 * x / wide * np.pi + 2. * seed) - .030 * x / wide + .020 * upper + .004 * g.noise(np.c_[x, x * 0. + 1.], .02, seed)
    t = np.linspace(0., 1., rows)[:, None]
    at = (front[None] * (1. - t) + (run[-1] - back)[None] * t)
    take = lambda a: np.stack([np.interp(at, run, a[:, k]) for k in range(3)], axis=-1)
    # Past the first and last way point it hangs on in the same direction.
    past = np.minimum(at, 0.)[..., None] * g.unit(path[1] - path[0]) + np.maximum(at - run[-1], 0.)[..., None] * g.unit(path[-1] - path[-2])
    loose = np.maximum(g.step(.16, .02, at), g.step(run[-1] - .16, run[-1] - .02, at))
    wave = .0045 * loose * np.sin(2. * np.pi * (x / wide * 1.35 + .12 * np.sin(9. * at)) + seed) + .0012 * g.noise(np.stack((at, np.broadcast_to(x, at.shape)), -1), .035, seed + 1)
    way = g.unit(take(n))
    p = take(path) + past + g.unit(take(side)) * x[None, :, None] + way * (h + .0018 * upper * np.sin(14. * at) + np.maximum(wave, -.35 * h - .0005))[..., None]
    # The lower layer lies on the clothes, the upper one keeps its distance to it.
    lift = np.maximum(gap + thick * .5 - skin.nearest(p[:, :9].reshape(-1, 3))[3].reshape(rows, 9), 0.)
    for _ in range(3):
        lift[1:-1] = np.maximum(lift[1:-1], .5 * (lift[:-2] + lift[2:]) * .9)
    mine = np.array([np.interp(x, x[:9], row) for row in lift])
    p = p + way * mine[..., None]
    u, v = np.tile(flat, (rows, 1)), at - at.min()
    dye = g.paint(p, colour, seed, mottle=.07)
    end = np.minimum(at - front[None], (run[-1] - back)[None] - at)
    stripe = np.maximum(g.step(.0045, .0030, np.abs(end - .030)), g.step(.0030, .0018, np.abs(end - .043))).ravel()
    dye[:, :3] = g.lerp(dye[:, :3], g.linear(band)[None], .75 * stripe[:, None])
    # Cloth in the shade of the upper layer.
    dye[:, :3] *= np.tile(np.r_[np.where(x[:9] > (.5 - over) * wide, .72, 1.), .8, .9, 1., np.ones(7)], rows)[:, None]
    piece = g.sheet(name, 'Linen', p, u, v, dye, thick, .0006, wear=.25, out=w.spine(path[:, 2].mean()) - (0., 0., .25), kind='cloth')
    table = g.soften(skin.weigh(path)[:, None].repeat(3, axis=1), 8)[:, 0]
    every = np.stack([np.interp(np.clip(at.mean(axis=1), 0., run[-1]), run, table[:, k]) for k in range(table.shape[1])], axis=1)
    w.add(g.spread(piece, np.repeat(every[:, None], cols, axis=1)))


def soft_shoulder(w, name, rounds=60):
    """Let the change from the back to the sleeve begin further back and end further down the sleeve. The shape stays.

    He is broad, and across 16 cm behind the armhole the jacket changed from the back to the arm. With both arms forward the
    cloth there had to double. rounds: how often the weights of neighbours are evened out.
    """
    b, made = w.body, w.shells[name]

    def zone(p):
        x, y, z = p.T
        return g.step(-.02, .05, y) * g.step(1.00, 1.08, z) * g.step(1.47, 1.40, z) * g.step(.05, .11, abs(x)) * g.step(.46, .38, abs(x))

    v, tri, table = made['v'], made['tri'], np.array(made['w'], 'd')
    e, k = g.edges_of(tri), .6 * zone(v)[:, None]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    use = np.flatnonzero(table.any(axis=0))
    for _ in range(rounds):
        mean = np.stack([np.bincount(e[:, 0], table[e[:, 1], j], len(v)) + np.bincount(e[:, 1], table[e[:, 0], j], len(v)) for j in use], axis=1) / count
        table[:, use] += k * (mean - table[:, use])
    moved = abs(table - made['w']).sum(axis=1).max() / 2.
    skin = g.Skin(v, tri, table)
    b.layers = [(*q[:2], table, *q[3:]) if q[0] is v else q for q in b.layers]
    b.trees.clear()
    made.update(w=table, skin=skin)
    for piece in w.pieces:
        if piece.name == name or piece.name.startswith(name + ' '):
            p = piece.near if piece.near is not None else piece.v
            piece.w = g.lerp(g.dense(piece.w), skin.weigh(p), g.step(0., .04, zone(p))[:, None])
    print(f'SOFT SHOULDER {name}: up to {100. * moved:.0f} percent of a point\'s weight moved on', flush=True)


OWN = {'towel': towel, 'soft_shoulder': soft_shoulder}
