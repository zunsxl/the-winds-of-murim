"""Steps of 01's own: the lower ends of the load ropes belong to the crate."""
import numpy as np

import core
import garment as g


def load_end(w, name, new, long=.15, sides=8):
    """Make the last `long` metres of a rope a piece of its own, `new`. Rig ties a whole rope to the cloth it lies on. This piece it can
    tie to the crate, see "tails" in rig.json. The rope runs on for three segments inside it, a little thinner, so that no cut opens
    between them when the person turns.
    """
    rope = w.named(name)[0]
    count = (len(rope.v) - 2) // sides
    run = g.lengths(rope.v[:count * sides].reshape(count, sides, 3).mean(axis=1))
    first = int(np.searchsorted(run, run[-1] - long))
    ring = np.where(np.arange(len(rope.v)) < count * sides, np.arange(len(rope.v)) // sides, np.where(np.arange(len(rope.v)) == count * sides, 0, count - 1))
    at = np.where(rope.faces < 0, ring[rope.faces[:, :1]], ring[rope.faces])

    def part(faces):
        used = np.unique(rope.faces[faces][rope.faces[faces] >= 0])
        place = np.full(len(rope.v), -1)
        place[used] = np.arange(len(used))
        out = g.Piece(name, rope.tile, rope.v[used], np.where(rope.faces[faces] < 0, -1, place[rope.faces[faces]]), rope.uv[faces], rope.dye[used],
                      g.dense(rope.w)[used], kind=rope.kind)
        out.near = rope.near[used] if rope.near is not None else None
        return out

    inside = min(first + 3, count - 2)
    thin = (ring > first) & (ring <= inside)
    middle = rope.v[:count * sides].reshape(count, sides, 3).mean(axis=1)
    end = part(at.min(axis=1) >= first)
    rope.v = np.where(thin[:, None], middle[ring] + .86 * (rope.v - middle[ring]), rope.v)
    rest = part(at.max(axis=1) <= inside)
    end.name = new
    for key in ('v', 'faces', 'uv', 'dye', 'w', 'near'):
        setattr(rope, key, getattr(rest, key))
    w.add(end)
    print(f'LOAD END {new}: {count - first} of {count} rings', flush=True)


def _crossed(upper, lower, out, need, wide=.055):
    """How far each point of the line `upper` has to move along `out` to lie over the line `lower`."""
    d = np.linalg.norm(upper[:, None] - lower[None], axis=2)
    i, j = np.unravel_index(d.argmin(), d.shape)
    height = (upper[i] - lower[j]) @ out[i]
    along = np.abs(g.lengths(upper) - g.lengths(upper)[i])
    return max(need - height, 0.) * g.step(wide, .008, along)


def rope_over(w, upper, lower, radius=.0068, sides=8):
    """Lift one rope over another one where they cross. They ran through each other."""
    pieces = [w.named(n)[0] for n in (upper, lower)]
    lines = [q.v[:(len(q.v) - 2) // sides * sides].reshape(-1, sides, 3).mean(axis=1) for q in pieces]
    up, low = lines
    out = g.unit((up - w.spine(up[:, 2])) * [1., 1., 0.])
    much = _crossed(up, low, out, 2. * radius + .001)
    move = out * much[:, None]
    move = np.concatenate((np.repeat(move, sides, axis=0), move[[0, -1]]))
    pieces[0].v = pieces[0].v + move[:len(pieces[0].v)]
    if pieces[0].near is not None and len(pieces[0].near) == len(pieces[0].v):
        pieces[0].near = pieces[0].near + move[:len(pieces[0].v)]
    print(f'ROPE OVER {upper}: {1000. * much.max():.0f} mm over {lower}', flush=True)


def _round_box(v, low, high, radius, sides=8):
    """Rings of a rope round a box: its middle line outside the faces, two rings close to every corner."""
    ring = v.reshape(-1, sides, 3)
    c = ring.mean(axis=1)
    middle, off = .5 * (low + high), radius + .0006
    new = c.copy()
    for k, q in enumerate(c):
        far = (q - middle)[:2] / (.5 * (high - low)[:2])
        a = int(np.argmax(np.abs(far)))                                  # the face that this ring lies on
        b, side = 1 - a, np.sign(far)
        new[k, a] = high[a] + off if side[a] > 0. else low[a] - off
        edge = high[b] - .004 if side[b] > 0. else low[b] + .004
        if abs(q[b] - edge) < .030:
            new[k, b] = edge
    return (ring + (new - c)[:, None]).reshape(-1, 3)


def rope_round(w, rope, posts, radius=.0062):
    """Lead the ropes of the crate round its corner posts. Their middle line ran inside these, so every corner cut them off."""
    import strip
    gear = w.ctx.gear
    v = core.vertices(gear)
    box, pick = v[strip.pick(w.ctx, [posts])], np.flatnonzero(strip.pick(w.ctx, [rope]))
    low, high = box.min(axis=0), box.max(axis=0)
    v[pick] = np.concatenate([_round_box(v[q], low, high, radius) for q in np.split(pick, 2)])
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'ROPE ROUND {rope}: {len(pick)} points', flush=True)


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


def blunt(w, at, rings=2, passes=30):
    """Draw a thorn of the old sculpt back to the edge it grows from. at: its tip, bind pose. rings: how many rings of points round
    the tip give way, the outer ones least.
    """
    b = w.body
    e = g.edges_of(b.tri[~b.gone])
    used = np.unique(e)
    tip = used[np.linalg.norm(b.v[used] - np.asarray(at), axis=1).argmin()]
    ring = np.full(len(b.v), rings + 1)
    ring[tip] = 0
    for k in range(rings):
        on = ring <= k
        hit = np.r_[e[on[e[:, 0]], 1], e[on[e[:, 1]], 0]]
        ring[hit] = np.minimum(ring[hit], k + 1)
    share = (1. - ring / (rings + 1.)) * ~b.head
    count = np.maximum(np.bincount(e.ravel(), minlength=len(b.v)), 1)[:, None]
    v = b.v.copy()
    for _ in range(passes):
        mean = np.stack([np.bincount(e[:, 0], v[e[:, 1], c], len(v)) + np.bincount(e[:, 1], v[e[:, 0], c], len(v)) for c in range(3)], axis=1) / count
        v += .5 * share[:, None] * (mean - v)
    far = np.linalg.norm(v - b.v, axis=1)
    b.reshape(v)
    print(f'BLUNT: tip at {b.v[tip].round(3).tolist()}, {int((ring <= rings).sum())} points, by at most {1000. * far.max():.0f} mm', flush=True)


# One step for several people: folds that start under the belt.
OWN = {'rope_over': rope_over, 'rope_round': rope_round, 'tuck_top': tuck_top, 'keep_under': core.hook(16, 'costume').keep_under, 'calm_hem': core.hook(16, 'costume').calm_hem, 'pulled_folds': core.hook(16, 'costume').pulled_folds, 'load_end': load_end, 'blunt': blunt}
