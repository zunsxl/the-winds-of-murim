"""Let the split front of the escort's coat and under-skirt close as one while he walks.

Each front panel followed its own thigh alone. In walk steps 3 to 5 the right panel came forward through the left one, which lies
over it at the belt. Where the two lie on each other they now share the pull of both legs, and that fades out towards the sides.
The under-skirt goes with the coat that covers it, so neither comes through the other.
"""
import numpy as np

import garment as g
import rig_skin as skins
from rig import place
from rig_weights import names_of

COAT, UNDER = 'Coat front', 'Under panel front'
SHARE = {'left': .45, 'right': .54}     # of the other leg's pull at the overlap. Together about 1, so both panels go the same way
FADE = .2                               # metres from the overlap towards the side over which that share runs out
STRAIGHT = .9                           # share of the shin's pull that goes to the thigh there
ROUNDS = 60                             # of evening out over the cloth


def _rims(at, names):
    """How far each coat panel reaches across the middle in the stance, by height: left panel's limit first."""
    out = []
    for other, pick in (('right', np.max), ('left', np.min)):
        p = at[names == f'{COAT} {other}']
        z = np.linspace(p[:, 2].min(), p[:, 2].max(), 50)
        out.append((z, np.array([pick(p[abs(p[:, 2] - h) < .02, 0]) for h in z])))
    return out


def _even(cloth, rows, table, ease):
    """Even out the weights of a panel. Points in one place stay together."""
    v, own = cloth.v[rows], np.full(len(cloth.v), -1)
    own[rows] = np.arange(len(rows))
    tri = own[cloth.tri]
    tri = tri[(tri >= 0).all(axis=1)]
    first, own = np.unique(np.round(v, 5), axis=0, return_index=True, return_inverse=True)[1:]
    own = own.ravel()
    edges = own[np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [0, 2]]))]
    edges = np.unique(np.sort(edges[edges[:, 0] != edges[:, 1]], axis=1), axis=0)
    a, b = np.concatenate((edges, edges[:, ::-1])).T
    used = np.flatnonzero(table.any(axis=0))
    x, ease, count = table[first][:, used], .5 * ease[first][:, None], len(first)
    near = np.maximum(np.bincount(a, minlength=count), 1)[:, None]
    for _ in range(ROUNDS):
        mean = np.stack([np.bincount(a, c[b], count) for c in x.T], axis=1) / near
        x += ease * (mean - x)
    table[:, used] = x[own]
    return table


def weigh(ctx, rig, parts):
    cloth = next(p for p in parts if p.name == 'Garments')
    names, stance = names_of(cloth), rig.world()
    worn, full = cloth.posed(stance), skins.dense(cloth.ids, cloth.w, len(rig.names))
    twin = np.array([rig.ids.get(n[:-1] + {'l': 'r', 'r': 'l'}.get(n[-1], ''), k) if n[-2:] in ('_l', '_r') else k
                     for k, n in enumerate(rig.names)])
    done = []
    for side, s, (z, edge) in zip(('left', 'right'), (1., -1.), _rims(worn, names)):
        coat, under = (np.flatnonzero(names == f'{layer} {side}') for layer in (COAT, UNDER))
        share = 1. - g.step(0., FADE, s * (worn[coat, 0] - np.interp(worn[coat, 2], z, edge)))
        table = full[coat]
        table += SHARE[side] * share[:, None] * (table[:, twin] - table)
        for tail in 'lr':
            shin, thigh = rig.ids['calf_' + tail], rig.ids['thigh_' + tail]
            moved = STRAIGHT * share * table[:, shin]
            table[:, shin] -= moved
            table[:, thigh] += moved
        full[coat] = _even(cloth, coat, table, np.clip(3. * share, 0., 1.))
        far = ((worn[under][:, None] - worn[coat][None]) ** 2).sum(axis=2)
        near = np.argsort(far, axis=1)[:, :6]
        part = 1. / (np.take_along_axis(far, near, axis=1) + 1e-5)
        lead = np.einsum('nk,nkj->nj', part / part.sum(axis=1, keepdims=True), full[coat][near])
        full[under] = _even(cloth, under, lead, np.ones(len(under)))
        done += [coat, under]
    rows = np.concatenate(done)
    ids, w = skins.sparse(full[rows])
    cloth.ids[rows], cloth.w[rows] = 0, 0.
    cloth.ids[rows, :ids.shape[1]], cloth.w[rows, :ids.shape[1]] = ids, w
    # The stance stays as Costume draped it.
    m = np.einsum('nk,nkij->nij', cloth.w[rows], stance[cloth.ids[rows]])
    cloth.v[rows] = np.linalg.solve(m[:, :3, :3], (worn[rows] - m[:, :3, 3])[:, :, None])[:, :, 0]
    place(cloth)
    print(f'FRONT 16: {len(rows)} points of the split fronts share the pull of both legs', flush=True)
