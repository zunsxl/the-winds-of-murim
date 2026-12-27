"""A step of 09's own: slits in the long coat that are closed while the person stands."""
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


OWN = {'slit_at_rest': slit_at_rest}
