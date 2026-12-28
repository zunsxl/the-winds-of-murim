"""Steps of 03's own: a loose end of the old belt goes, and the left thigh gives way behind the apron."""
import numpy as np

import garment as g
import strip


def drop_crumb(w, at, most=300, reach=.03):
    """Take away one small part of the sculpt that comes loose when the build cuts away what lies deep under the clothes.

    at: a place on it, in the bind pose. most: its largest number of points. It does its work after that cut, for before it the
    part still hangs together with the body. When nothing loose is there, it says so and the build goes on.
    """
    b, usual = w.body, w.body.conceal

    def conceal(*a, **k):
        usual(*a, **k)
        left = np.flatnonzero(~b.gone)
        label = strip.islands(len(b.v), b.tri[left])
        used = np.zeros(len(b.v), bool)
        used[b.tri[left]] = True
        near = used & (np.linalg.norm(b.v - np.asarray(at), axis=1) < reach)
        size = np.bincount(label[used], minlength=label.max() + 1)
        small = [k for k in np.unique(label[near]) if size[k] <= most]
        crumb = np.isin(label[b.tri[left][:, 0]], small)
        b.gone[left[crumb]] = True
        if small:
            print(f'DROP CRUMB: {len(small)} part, {int(size[small].sum())} points', flush=True)
        else:
            print(f'DROP CRUMB: nothing loose near {at}, parts there have {[int(size[k]) for k in np.unique(label[near])]} points', flush=True)

    b.conceal = conceal


def calm_sash(w, name, at, reach, rounds, down):
    """Take a lump out of a sash that was wound over something which is gone later, here the loose end of the old belt.

    at: its middle in the bind pose, reach: metres round it. Points move sideways, or down, never up, or one would look under the
    edge. down: how much lower the lower edge hangs there. What lies under the sash has to give way afterwards: settle().
    """
    piece = w.named(name)[0]
    v, e = piece.v.copy(), g.edges_of(np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)[:, :3])
    k = g.step(reach, .45 * reach, np.linalg.norm(v - np.asarray(at), axis=1))[:, None]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    for _ in range(rounds):
        mean = np.stack([np.bincount(e[:, 0], v[e[:, 1], c], len(v)) + np.bincount(e[:, 1], v[e[:, 0], c], len(v)) for c in range(3)], axis=1) / count
        way = mean - v
        way[:, 2] = np.minimum(way[:, 2], 0.)
        v += .6 * k * way
    turn = np.degrees(np.arctan2(v[:, 0], -v[:, 1]))
    low = np.array([v[abs((turn - q + 180.) % 360. - 180.) < 7., 2].min() for q in turn])
    v[:, 2] -= down * k[:, 0] * g.step(.030, .004, v[:, 2] - low)
    move = v - piece.v
    piece.v = v
    if piece.near is not None:
        piece.near = piece.near + move
    print(f'CALM SASH {name}: by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


OWN = {'calm_sash': calm_sash, 'drop_crumb': drop_crumb}
