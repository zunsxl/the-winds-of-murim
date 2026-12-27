"""An old cord out of sight under the tea host's apron, a step only she needs."""
import numpy as np

import garment as g


def press_behind(w, on, places, radius, deep=.005, reach=.020):
    """Press what is left of the sculpted clothes behind a garment, round a few places. A scrap of old cord came through.

    It goes straight in towards the middle of the body: in such a crumpled scrap the normals point anywhere. on: the garment that
    has to cover it. places: [x, y, z], bind pose. radius: metres round each, the push fades out over its outer third. deep: metres
    behind the outer side of the cloth. reach: what stands further out in front is something else, such as a hand.
    """
    b, piece = w.body, w.named(on)[0]
    f = np.asarray(piece.faces)
    skin = g.Skin(piece.v, np.concatenate((f[:, :3], f[f[:, 3] >= 0][:, [0, 2, 3]])))
    far = np.min([np.linalg.norm(b.v - np.asarray(q), axis=1) for q in places], axis=0)
    near = np.flatnonzero((far < radius) & (b.arm < .2))
    way = g.unit((b.v[near] - w.spine(b.v[near, 2])) * [1., 1., 0.])
    hit, _ = skin.ray(b.v[near] + way * .10, -way, .16)                  # the outer side of the garment
    out = g.dot(b.v[near] - hit, way)
    push = np.where(np.isfinite(out) & (out > -deep) & (out < reach), out + deep, 0.) * g.step(radius, .67 * radius, far[near])
    v = b.v.copy()
    v[near] -= way * push[:, None]
    print(f'PRESS BEHIND {on}: {int((push > 2e-4).sum())} points in by at most {1000. * push.max():.0f} mm', flush=True)
    b.reshape(v)


OWN = {'press_behind': press_behind}
