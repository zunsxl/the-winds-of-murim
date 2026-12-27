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


OWN = {'remember_hang': remember_hang, 'hang_again': hang_again, 'under_armour': under_armour}
