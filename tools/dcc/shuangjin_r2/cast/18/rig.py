"""Let the patch on the loom keeper's long apron go with the cloth right under it. Its own settled weights differed a little, and where the
apron bends over the knee in the first step the cloth came through the middle of the patch."""
import numpy as np

import garment as g
import rig_skin as skins
from rig_weights import names_of

PATCH, CLOTH = 'Long apron darn', 'Long apron'


def weigh(ctx, rig, parts):
    part = next(p for p in parts if p.name == 'Garments')
    names = names_of(part)
    mine, under = np.flatnonzero(np.char.startswith(names, PATCH)), part.tri[(names[part.tri] == CLOTH).all(axis=1)]
    co, _, face, _ = g.Skin(part.v, under).nearest(part.v[mine])
    corner = under[face]
    a, b, c = part.v[corner].astype('d').transpose(1, 0, 2)
    u, v, d = b - a, c - a, co - a
    uu, uv, vv, du, dv = (g.dot(p, q) for p, q in ((u, u), (u, v), (v, v), (d, u), (d, v)))
    whole = np.maximum(uu * vv - uv * uv, 1e-18)
    s, t = (vv * du - uv * dv) / whole, (uu * dv - uv * du) / whole
    share = np.clip(np.stack((1. - s - t, s, t), axis=1), 0., 1.)
    share /= share.sum(axis=1, keepdims=True)
    table = sum(share[:, k, None] * skins.dense(part.ids[corner[:, k]], part.w[corner[:, k]], len(rig.names)) for k in range(3))
    part.ids[mine], part.w[mine] = skins.sparse(table)
    print(f'PATCH {PATCH}: {len(mine)} points go with the cloth under them', flush=True)
