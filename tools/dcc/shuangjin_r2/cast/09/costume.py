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
            # The rear slit lay over the right calf. Bring it between the feet, easing both halves to the side vent.
            seam = np.where(own, -.064, -.040)
            spread = np.where(own, .018, -.018) * g.step(.871, .753, z)
            move[:, 0] = g.step(.246, .026, abs(x - seam)) * (.052 * g.step(.835, .652, z) + spread)
        elif name == 'Coat front':
            move[:, 0] = g.step(.175, .02, abs(x)) * g.step(.79, .65, z) * np.where(own, .006, -.006)
        across = x + move[:, 0] - .003
        move[:, 1] = g.lerp(-.052, .080, back) * g.step(.755, .307, z) * g.step(.272, .030, abs(across))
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
        table = np.zeros((len(z), len(b.names)))
        table[:, b.col['pelvis']] = 1. - leg
        for tail, side in zip('lr', (share, 1. - share)):
            table[:, b.col['thigh_' + tail]] = leg * side * (1. - shin)
            table[:, b.col['calf_' + tail]] = leg * side * shin
        piece.w = table
        if vent and name == piece.name:
            w.add(pleat(piece, left, right, name == 'Coat front'))


OWN = {'slit_at_rest': slit_at_rest}
