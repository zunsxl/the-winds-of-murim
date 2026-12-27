"""Steps of 16's own: where a fold of the mantle is pinched or bends sharply, its lining may not show through the cloth,
and the slit behind stays closed while the person stands."""
import numpy as np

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


OWN = {'over_boot': over_boot, 'line_alike': line_alike, 'remember_hang': remember_hang, 'hang_again': hang_again, 'draw_in': draw_in, 'corners_back': corners_back}
