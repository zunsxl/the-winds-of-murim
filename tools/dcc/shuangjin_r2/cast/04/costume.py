"""Steps of 04's own: the front of a knee gives way behind the torn hem of the tunic, and the hem stands out over it."""
import numpy as np

import costume_cloth
import garment as g


def set_back(w, side, low, high, much, sharp=(-.15, .6)):
    """Set the front of a trouser leg back, where an apron hides it. Seen from the side and from behind the leg keeps its shape.

    low, high: heights between which this grows to `much` metres. sharp: from where to where round the leg, 1 is straight ahead.
    """
    piece = w.named('Trouser leg_' + side)[0]
    rows, cols, _ = piece.notes['ring']
    middle = piece.near[:rows * cols].reshape(rows, cols, 3).mean(axis=1)
    middle = middle[np.argsort(middle[:, 2])]

    def back(p):
        out = p[:, :2] - np.stack([np.interp(p[:, 2], middle[:, 2], middle[:, k]) for k in (0, 1)], axis=1)
        ahead = -out[:, 1] / np.maximum(np.linalg.norm(out, axis=1), 1e-6)              # -Y is the front
        return np.c_[np.zeros(len(p)), much * g.step(low, high, p[:, 2]) * g.step(*sharp, ahead), np.zeros(len(p))]

    move = back(piece.near)
    piece.v, piece.near = piece.v + move, piece.near + move
    print(f'SET BACK {piece.name}: by {1000. * np.linalg.norm(move, axis=1).max():.0f} mm in front', flush=True)


def wider_hem(w, name, side, low, high, much, turn):
    """Let a hem stand further out just above the knee, so that a bent knee stays under it. Its fringe goes along.

    side: whose leg hangs behind it. low, high: from `high` down to `low` this grows to `much` metres. turn: [a, b, c, d] degrees
    round the body, 0 in front and 90 at the left: it grows from a to b and ends from c to d.
    """
    b = w.body
    knee, hip = b.joint('calf_' + side), b.joint('thigh_' + side)

    def out(p):
        t = np.clip((p[:, 2] - knee[2]) / (hip[2] - knee[2]), -1., 1.)[:, None]
        way = (p - knee - (hip - knee) * t) * [1., 1., 0.]
        way /= np.maximum(np.linalg.norm(way, axis=1), 1e-6)[:, None]
        at = np.degrees(np.arctan2(p[:, 0], -p[:, 1])) % 360.
        return way * (much * g.step(high, low, p[:, 2]) * g.step(turn[0], turn[1], at) * g.step(turn[3], turn[2], at))[:, None]

    for piece in w.pieces:
        if piece.name.startswith(name):
            move = out(piece.v)
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
            print(f'WIDER HEM {piece.name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def lay_flat(w, name, at, reach, rounds):
    """Take a lump out of a panel that was draped over a bit of the old belt. Points move sideways only, so its edges stay at their
    height. at: the middle of the lump in the bind pose, reach: metres round it. The body under it has to give way afterwards: settle().
    """
    piece = w.named(name)[0]
    v, e = piece.v.copy(), g.edges_of(np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)[:, :3])
    k = g.step(reach, .45 * reach, np.linalg.norm(v - np.asarray(at), axis=1))
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)
    for _ in range(rounds):
        for c in (0, 1):
            mean = (np.bincount(e[:, 0], v[e[:, 1], c], len(v)) + np.bincount(e[:, 1], v[e[:, 0], c], len(v))) / count
            v[:, c] += .6 * k * (mean - v[:, c])
    move = v - piece.v
    piece.v = v
    if piece.near is not None:
        piece.near = piece.near + move
    print(f'LAY FLAT {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def open_slit_torn(w, pairs, **rules):
    """open_slit(), and then every fringe of these panels moves with the last row of its panel, point by point."""
    names = [n for pair in pairs for n in pair]

    def hem(name):
        piece = w.named(name)[0]
        rows, cols, _ = piece.notes['grid']
        last = np.arange((rows - 1) * cols, rows * cols)
        return piece.v[last].copy(), g.dense(piece.w)[last]

    before = {n: hem(n)[0] for n in names}
    costume_cloth.open_slit(w, pairs, **rules)
    for piece in w.pieces:
        name = piece.name[:-5]
        if not piece.name.endswith(' fray') or name not in before:
            continue
        now, table = hem(name)
        cols, own = len(now), len(piece.v) // 3
        pick = np.unique(np.r_[np.arange(0, cols, round((cols - 1) / (own - 1))), cols - 1])
        move = np.tile((now - before[name])[pick], (3, 1))
        piece.v, piece.w = piece.v + move, np.tile(table[pick], (3, 1))
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'OPEN SLIT TORN {piece.name}: its threads go by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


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


OWN = {'set_back': set_back, 'wider_hem': wider_hem, 'lay_flat': lay_flat, 'open_slit_torn': open_slit_torn, 'shift': shift}
