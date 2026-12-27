"""Steps of 24's own: slits in a coat whose hem is torn, and the slit behind stays closed while the person stands."""
import numpy as np

import costume_cloth
import garment as g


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


OWN = {'open_slit_torn': open_slit_torn, 'remember_hang': remember_hang, 'hang_again': hang_again, 'under_armour': under_armour}
