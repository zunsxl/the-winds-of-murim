"""Steps of 04's own: the front of a knee gives way behind the torn hem of the tunic, and the hem stands out over it."""
import numpy as np

import garment as g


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


OWN = {'wider_hem': wider_hem, 'lay_flat': lay_flat, 'shift': shift}
