"""The inspector's long coat, with walking pleats behind the vents."""
import numpy as np

import costume_cloth
import garment as g


def slit_at_rest(w, name, pose='stance', **rules):
    """vent(), and then the cloth hangs in `pose` as it did in one piece. There a leg already stands aside, and a half that follows
    it alone would leave the slit open by 2 to 3 cm. rules: those of vent().
    """
    b = w.body
    before = {p.name: (p.v.copy(), g.dense(p.w).copy()) for p in w.pieces if p.name.startswith(name)}
    costume_cloth.vent(w, name, **rules)
    for piece in w.pieces:
        if piece.name not in before:
            continue
        old, table = before[piece.name]
        of = np.arange(len(piece.v))
        for k in range(len(old), len(of)):                 # the points of the second edge are new: which one was it?
            of[k] = np.linalg.norm(old - piece.v[k], axis=1).argmin()
        gap = piece.v - old[of]
        rest = b.move(old[of], table[of], pose) + gap
        move = b.unpose(rest, g.dense(piece.w), pose) - piece.v
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'SLIT AT REST {piece.name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def banks(piece):
    """The paired outside rows that vent() cut apart, and the side of every point, including lining and rim."""
    rows, cols, ring = piece.notes['grid']
    size = rows * cols
    original = 2 * size + len(ring)
    # vent() duplicates the two faces of one column and the single point on the turned hem.
    count = (len(piece.v) - original) // 2
    first = rows - count
    row = piece.v[first * cols:(first + 1) * cols]
    column = int(np.linalg.norm(row - piece.v[original], axis=1).argmin())
    one = np.arange(first, rows) * cols + column
    two = original + np.arange(count)
    before = np.zeros(len(piece.v), bool)
    before[:original] = np.r_[np.arange(size), np.arange(size), ring] % cols <= column
    return (one, two, before) if row[0, 0] > row[-1, 0] else (two, one, ~before)


def pleat(piece, left, right, front):
    """Fold a strip of the lining in behind the two turned edges. Each lip takes the weight of its own seam.

    The fold has room to open lengthwise in a step. A short flat turn keeps its two inside faces apart.
    """
    a, b = piece.v[right], piece.v[left]
    height = .5 * (a[:, 2] + b[:, 2])
    depth = .004 + (.065 if front else .062) * g.step(.86, .705, height)
    t = np.r_[np.linspace(0., .486, 6), np.linspace(.514, 1., 6)]
    across = np.r_[np.linspace(0., .31, 6), np.linspace(.69, 1., 6)]
    fold = .85 * (1. - abs(2. * t - 1.)) + .15 * np.sin(np.pi * t)
    inward = 1. if front else -1.
    points = g.lerp(a[:, None], b[:, None], t[None, :, None])
    points[..., 0] = a[:, 0:1] + (b[:, 0:1] - a[:, 0:1]) * across + .004 * (across - .5)
    points[..., 1] += inward * (.004 + depth[:, None] * fold)
    u = np.c_[np.zeros(len(a)), np.cumsum(np.linalg.norm(np.diff(points, axis=1), axis=2), axis=1)]
    v = np.r_[np.zeros((1, len(t))), np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=2), axis=0)]
    dye = g.paint(points, '29292B', seed=21, mottle=.05)
    lining = g.sheet(piece.name + ' pleat', 'Linen', points, u, v, dye, thick=.00065, hem=.00012, out=[0., -inward, 0.])
    return g.spread(lining, g.lerp(piece.w[right, None], piece.w[left, None], t[None, :, None]))


CALM = .2           # how much less of the calf the cloth left of the rear slit takes


def lap_of(z):
    """How far each edge of the rear slit keeps from the middle, metres. At its upper end they close, where a short gap stood open."""
    return .007 * g.step(.72, .56, z) - .004 * g.step(.90, .82, z) * g.step(.60, .72, z)


def dress(w):
    """Keep the brocade on the coat as the weight shifts between legs, leaving room for the returning calf."""
    b = w.body
    for piece in list(w.pieces):
        name = piece.name.removesuffix(' border')
        if name not in ('Coat front', 'Coat back', 'Coat side left', 'Coat side right'):
            continue
        x, y, z = piece.v.T
        back = g.step(-.042, .105, y)
        vent = name in ('Coat front', 'Coat back')
        if vent and name == piece.name:
            left, right, own = banks(piece)
        else:
            # The border is cut along the same thread and vent() has already assigned it to the corresponding leg.
            own = piece.w[:, b.col['thigh_l']] + piece.w[:, b.col['calf_l']] > .48
        move = np.zeros_like(piece.v)
        if name == 'Coat back':
            # The rear slit lay over the right calf. Bring it between the feet, all of it, so that it runs straight. The cloth eases into
            # this under the belt and towards the side vents.
            seam = np.where(own, -.064, -.040)
            spread = np.where(own, 1., -1.) * lap_of(z)
            move[:, 0] = g.step(.246, .026, abs(x - seam)) * (.052 * g.step(1.05, .885, z) + spread)
        elif name == 'Coat front':
            move[:, 0] = g.step(.175, .02, abs(x)) * np.where(own, 1., -1.) * (.001 * g.step(.79, .65, z) - .003 * g.step(.88, .80, z) * g.step(.56, .68, z))
        across = x + move[:, 0] - .003
        move[:, 1] = g.lerp(-.052, .080, back) * g.step(.755, .307, z) * g.step(.272, .030, abs(across))
        if name == 'Coat side right':
            # Its rear edge goes along with the rear panel, or the seam between them stands open.
            follow = g.step(.02, .10, y) * g.step(.246, .026, abs(x + .040))
            move[:, 0] += follow * (.052 * g.step(1.05, .885, z) - lap_of(z))
        if name == 'Coat side left':
            lap = g.step(.037, .11, y) * g.step(.96, .70, z)
            move += lap[:, None] * [.0025, .005, 0.]
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move

        span = g.lerp(.165, .15, g.step(.31, .665, z))
        other = g.lerp(.39, .375, back) * (1. - np.clip(abs(across) / span, 0., 1.))
        share = g.lerp(np.clip(.5 + .5 * across / span, 0., 1.), np.where(own, 1. - other, other), g.step(.72, .64, z))
        leg = g.step(1.04, .69, z)
        shin = g.step(g.lerp(.66, .69, back), g.lerp(.105, .254, back), z)
        # Left of the rear slit the hem lags behind the calf, or its corner flicks up into a point.
        shin = shin * (1. - CALM * back * own * g.step(.17, .05, abs(across)))
        table = np.zeros((len(z), len(b.names)))
        table[:, b.col['pelvis']] = 1. - leg
        for tail, side in zip('lr', (share, 1. - share)):
            table[:, b.col['thigh_' + tail]] = leg * side * (1. - shin)
            table[:, b.col['calf_' + tail]] = leg * side * shin
        piece.w = table
        if vent and name == piece.name:
            w.add(pleat(piece, left, right, name == 'Coat front'))
    tail_on_coat(w)


def tail_on_coat(w, name='Belt tongue', gap=.0022, high=1.035, reach=.055):
    """Let the hanging end of the belt lie on the coat with its whole width. It turned with the left thigh alone while the coat under it
    follows both legs, so the coat came through it below the sash. gap: metres between the two. high: above this it lies on the sash.
    """
    tail = w.named(name)[0]
    cloth = [q for q in w.pieces if q.name in ('Coat front', 'Coat side left', 'Coat side right')]
    tri, base = [], 0
    for q in cloth:
        tri.append(np.concatenate((q.faces[:, :3], q.faces[q.faces[:, 3] >= 0][:, [0, 2, 3]])) + base)
        base += len(q.v)
    skin = g.Skin(np.concatenate([q.v for q in cloth]), np.concatenate(tri), np.concatenate([g.dense(q.w) for q in cloth]))
    cols = 4
    rows = (len(tail.v) + 4 - 2 * cols) // (2 * cols + 2)
    size = rows * cols
    ring = np.r_[np.arange(cols), np.arange(1, rows) * cols + cols - 1, (rows - 1) * cols + np.arange(cols - 2, -1, -1),
                 np.arange(rows - 2, 0, -1) * cols]
    under = tail.v[size:2 * size].reshape(rows, cols, 3)
    out = tail.v[:size].reshape(rows, cols, 3) - under
    n = g.unit(out.mean(axis=1))
    lift = np.zeros(rows)
    for _ in range(4):
        # Points between the corners count, too: the coat is round and the tail is flat.
        s = np.linspace(0., rows - 1., 6 * rows)
        k = np.minimum(s.astype(int), rows - 2)
        f = (s - k)[:, None, None]
        p = under + (n * lift[:, None])[:, None]
        p = g.lerp(p[k], p[k + 1], f)
        across = np.linspace(0., cols - 1., 10)
        c = np.minimum(across.astype(int), cols - 2)
        p = g.lerp(p[:, c], p[:, c + 1], (across - c)[None, :, None])
        way = np.repeat(n[k][:, None], len(across), axis=1)
        hit, _ = skin.ray((p + way * reach).reshape(-1, 3), -way.reshape(-1, 3), 2. * reach)
        high_over = g.dot(p.reshape(-1, 3) - hit, way.reshape(-1, 3)).reshape(len(s), -1)
        short = gap - np.min(np.where(np.isfinite(high_over), high_over, 9.), axis=1)
        short = np.where((p[..., 2].mean(axis=1) < high) & (short > -1.), short, np.where(p[..., 2].mean(axis=1) < high, -9., 0.))
        rise = np.array([short[abs(s - r) <= 1.].max() for r in range(rows)])
        rise = np.where(rise < -1., 0., np.maximum(rise, -.008))          # it may also sink on to the coat, where it stood off
        lift += rise
        # No kinks: a row rises with its neighbours.
        for _ in range(3):
            q = np.pad(lift, 1, 'edge')
            lift = np.maximum(lift, .25 * q[:-2] + .5 * q[1:-1] + .25 * q[2:])
        if abs(rise).max() < 1e-4:
            break
    row = np.concatenate((np.repeat(np.arange(rows), cols), np.repeat(np.arange(rows), cols), ring // cols))
    move = (n * lift[:, None])[row]
    tail.v = tail.v + move
    if tail.near is not None:
        tail.near = tail.near + move
    z = tail.v[:, 2]
    tail.w = g.lerp(g.dense(tail.w), skin.weigh(tail.v), g.step(high + .012, high - .012, z)[:, None])
    print(f'TAIL ON COAT {name}: up by at most {1000. * lift.max():.1f}, down by {-1000. * lift.min():.1f} mm', flush=True)


OWN = {'slit_at_rest': slit_at_rest}
