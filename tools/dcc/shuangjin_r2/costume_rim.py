"""The open edge of sculpted hair ends inside the clothes it lies on. For cast/<NN>/costume.py."""
import numpy as np

import garment as g


def hide(w, on, box, reach, deep, far, close=None):
    """Bend that edge in when the build comes to its last step, when all hidden skin has gone and the edge is where it stays.

    on: names of the garments below it. box: [[left, right], [front, back], [low, high]], bind pose, where the edge runs. reach: how much
    of the hair beside the edge bends in with it. deep: metres below the outer side of the cloth where the edge ends up. far: an edge that
    is further from the cloth than this stays. close(b, t, edge, free, skin) comes after that: triangles and open edges of the body, which
    of its points a garment may move, and the clothes.
    """
    usual = w.body.conceal

    def conceal(*a, **k):
        usual(*a, **k)
        found = bend(w, on, box, reach, deep, far)
        if close is not None:
            close(w.body, *found)

    w.body.conceal = conceal


def _outside(w, on):
    """The side of these garments that one sees."""
    points, faces, weights = [], [], []
    for piece in w.named(on):
        f = np.asarray(piece.faces)
        f = np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]]))
        q = piece.v[f]
        middle = q.mean(axis=1)
        out = g.dot(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), middle - w.spine(middle[:, 2]) + [0., 0., .05]) > 0.
        faces.append(f[out] + sum(map(len, points)))
        points.append(piece.v)
        weights.append(g.dense(piece.w))
    return g.Skin(np.concatenate(points), np.concatenate(faces), np.concatenate(weights))


def bend(w, on, box, reach, deep, far):
    b = w.body
    _, one, same = np.unique(np.round(b.v, 5), axis=0, return_index=True, return_inverse=True)
    t = one[same.ravel()][b.tri[~b.gone]]
    e = np.sort(np.concatenate((t[:, :2], t[:, 1:], t[:, ::2])), axis=1)
    edge, count = np.unique(e, axis=0, return_counts=True)
    edge = edge[count == 1]
    edge = edge[np.all([(b.v[edge][..., k] > a) & (b.v[edge][..., k] < c) for k, (a, c) in enumerate(box)], axis=0).all(axis=1)]
    rim = b.v[np.unique(edge)]
    if not len(rim):
        raise ValueError(f'{w.p.i:02d} has no open edge in {box}')
    skin = _outside(w, on)
    free = ~(b.head | (b.neck > .59))                                    # head and neck belong to the face stage, the build stops if they move
    near = np.flatnonzero(free & np.all([(b.v[:, k] > a - reach) & (b.v[:, k] < c + reach) for k, (a, c) in enumerate(box)], axis=0))
    away = np.array([np.linalg.norm(rim - q, axis=1).min() for q in b.v[near]])
    near, away = near[away < reach], away[away < reach]
    at, n, _, high = skin.nearest(b.v[near])
    move = np.where(((high > -deep) & (high < far))[:, None], at - n * deep - b.v[near], 0.) * g.step(reach, .25 * reach, away)[:, None]
    v = b.v.copy()
    v[near] += move
    print(f'HIDE RIM: {len(rim)} points of the edge, {int((np.linalg.norm(move, axis=1) > 5e-4).sum())} points bend in by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)
    b.reshape(v)
    return t, edge, free, skin
