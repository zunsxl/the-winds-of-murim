"""Lay the loose hair chains and compute their skin weights. Plain Python, reads the arrays from read_source.py.

The upper hair is fused to the neck and back, so the chains take over gradually with distance from that join. Above
the bun line everything stays on the head. Nothing outside the loose hair changes.
"""
import json

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

from regions import HAIR, WORK, classify, load, smooth, weld

# Joint positions in metres, source space (+Z up, -Y forward, +X her left). The last point only ends the final joint.
BACK_Z = (1.470, 1.395, 1.320, 1.245, 1.165, 1.085, 1.005)
SIDE_Z = (1.530, 1.480, 1.430, 1.375, 1.320, 1.265)
CHAINS = {
    'back': [(.003, y, z) for y, z in zip((.085, .100, .108, .112, .108, .106, .106), BACK_Z)],
    'backl': [(x, y, z) for x, y, z in zip((.046, .052, .056, .058, .060, .062, .064),
                                           (.075, .092, .100, .104, .102, .102, .104), BACK_Z)],
    'outl': [(x, y, z) for x, y, z in zip((.078, .097, .108, .116, .124, .131, .135),
                                          (.040, .062, .078, .088, .092, .096, .098), BACK_Z)],
    'sidel': [(x, y, z) for x, y, z in zip((.074, .082, .088, .093, .099, .104),
                                           (-.070, -.050, -.033, -.026, -.034, -.046), SIDE_Z)],
}
for left in ('backl', 'outl', 'sidel'):
    CHAINS[left[:-1] + 'r'] = [(.0066 - x, y, z) for x, y, z in CHAINS[left]]
ORDER = ('back', 'backl', 'backr', 'outl', 'outr', 'sidel', 'sider')
ACROSS = ('outr', 'backr', 'back', 'backl', 'outl')
JOIN_REACH = .080  # metres of hair over which the chains take over from the body
FUSED_SHARE = .62  # most the chains may take between neck and shoulder blades, where the hair is one piece with the back


def joints():
    """(name, parent, head, tail) in export order, parents first."""
    rows = []
    for chain in ORDER:
        points = CHAINS[chain]
        for i in range(len(points) - 1):
            parent = 'head' if i == 0 else rows[-1][0]
            rows.append((f'hair_{chain}_{i + 1:02d}', parent, points[i], points[i + 1]))
    return rows


def along(points, z):
    """Position down a chain in joints. Below zero is above the first joint."""
    heights = np.array([p[2] for p in points])
    return np.interp(-z, -heights, np.arange(len(points))) - np.maximum(z - heights[0], 0.) / (heights[0] - heights[1])


def chain_weights(points, z, first, wide):
    """Weights of head (column 0) and this chain's joints. Each joint owns the length below it."""
    count = len(points) - 1
    u = np.clip(along(points, z) + .5, 0., count)
    low = np.minimum(u.astype(int), count - 1)
    part = smooth(0., 1., u - low)
    out = np.zeros((len(z), wide), 'f8')
    rows = np.arange(len(z))
    column = np.r_[0, np.arange(first, first + count)]
    out[rows, column[low]] += 1. - part
    out[rows, column[low + 1]] += part
    return out


def spread(v):
    """Share of each back chain by sideways position."""
    x = np.stack([np.interp(-v[:, 2], [-p[2] for p in CHAINS[c]], [p[0] for p in CHAINS[c]]) for c in ACROSS], 1)
    share = np.zeros((len(v), len(ACROSS)))
    share[:, 0] = 1.
    for i in range(1, len(ACROSS)):
        t = smooth(.15, .85, (v[:, 0] - x[:, i - 1]) / (x[:, i] - x[:, i - 1]))
        share *= (1. - t)[:, None]
        share[:, i] = t
    return share


def freedom(z):
    """Largest chain share by height: full at the bun and in the free ends, less where the hair is fused to the back."""
    return 1. - (1. - FUSED_SHARE) * smooth(1.46, 1.38, z) * smooth(1.06, 1.22, z)


def distance_from_join(v, tri, hair):
    """Metres along the hair surface from the nearest skin it is fused to, per vertex."""
    index = weld(v)
    n = index.max() + 1
    edge = index[np.concatenate([tri[hair][:, [0, 1]], tri[hair][:, [1, 2]], tri[hair][:, [2, 0]]])]
    ends = np.concatenate([tri[hair][:, [0, 1]], tri[hair][:, [1, 2]], tri[hair][:, [2, 0]]])
    edge, one = np.unique(np.sort(edge, axis=1), axis=0, return_index=True)  # a shared edge would add up twice
    size = np.linalg.norm(v[ends[one, 0]] - v[ends[one, 1]], axis=1) + 1e-7
    graph = coo_matrix((size, (edge[:, 0], edge[:, 1])), (n, n)).tocsr()
    both = np.intersect1d(index[tri[hair]], index[tri[~hair]])
    reach = dijkstra(graph, directed=False, indices=both, min_only=True)
    reach[~np.isin(np.arange(n), index[tri[hair]])] = 0.
    return reach[index]


def four(weights):
    """Keep the four strongest influences, normalised."""
    cut = np.sort(weights, axis=1)[:, -4][:, None]
    kept = np.where(weights >= np.maximum(cut, 1e-4), weights, 0.)
    extra = (kept > 0).sum(1) > 4
    for row in np.nonzero(extra)[0]:
        kept[row, np.argsort(-kept[row], kind='stable')[4:]] = 0.
    return kept / kept.sum(1, keepdims=True)


def blended(base, chain, share):
    return base * (1. - share)[:, None] + chain * share[:, None]


def body_weights(body, label, wide):
    v, tri, names = body['v'].astype('f8'), body['t'], list(body['names'])
    base = np.zeros((len(v), wide))
    base[:, :len(names)] = body['w']
    old = base.copy()
    first = {}
    for i, (name, *_ ) in enumerate(joints()):
        first.setdefault(name.split('_')[1], len(names) + i)
    head = names.index('head')

    def chain(kind, z):
        out = chain_weights(CHAINS[kind], z, first[kind], wide)
        out[:, head] += out[:, 0]
        out[:, 0] = 0.
        return out

    main = body['m'] == 0
    fused, hair = tri[main], label[main] == HAIR
    reach = distance_from_join(v, fused, hair)
    inside = np.zeros(len(v), bool)
    inside[np.unique(fused[hair])] = True
    share = np.where(inside, smooth(0., JOIN_REACH, reach), 0.) * freedom(v[:, 2])
    share *= v[:, 2] < CHAINS['back'][0][2] + .5 * (BACK_Z[0] - BACK_Z[1])
    share *= v[:, 1] > -.03  # the locks framing the face are moulded onto the cheek
    across = spread(v)
    fall = sum(chain(kind, v[:, 2]) * across[:, [i]] for i, kind in enumerate(ACROSS))
    # Loose cards. The pinned file stores 22 of them in the hair card slot.
    cards = tri[body['m'] == 2]
    index = weld(v)
    links = index[np.r_[cards[:, [0, 1]], cards[:, [1, 2]]]]
    n = index.max() + 1
    group = connected_components(coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), (n, n)), False)[1][index]
    used = np.unique(cards)
    chosen, kinds = fall.copy(), {}
    for part in np.unique(group[used]):
        mine = used[group[used] == part]
        p = v[mine]
        if p[:, 2].min() > 1.5:
            kinds[int(part)] = 'head'
            share[mine] = 0.
            continue
        left = 'l' if p[:, 0].mean() > 0 else 'r'
        if p[:, 1].min() < -.04:
            kind, limit = 'side' + left, .75
        elif p[:, 1].max() < .07:
            kind, limit = 'out' + left, .6
        else:
            kind, limit = '', 1.
        kinds[int(part)] = kind or 'back'
        if kind:
            chosen[mine] = chain(kind, p[:, 2])
        # Cards that rest on the shoulders keep part of the body's motion where they touch it.
        share[mine] = 1. - (1. - limit) * smooth(1.43, 1.34, p[:, 2])
        if not kind:
            share[mine] = freedom(p[:, 2])
    new = blended(old, chosen, share)
    changed = share > 0.
    new[changed] = four(new[changed])
    new[~changed] = old[~changed]
    return new, changed, share, kinds


def strand_weights(strands, names, wide):
    """The fine hairs beside the jaw follow the side chains. Lashes and head hair stay on the head."""
    v, tri = strands['v'].astype('f8'), strands['t']
    n = len(v)
    links = np.r_[tri[:, [0, 1]], tri[:, [1, 2]]]
    index = weld(v)
    links = index[links]
    group = connected_components(coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), (n, n)), False)[1][index]
    new = np.zeros((n, wide))
    new[:, names.index('head')] = 1.
    changed = np.zeros(n, bool)
    offset = {row[0]: len(names) + i for i, row in enumerate(joints())}
    for part in np.unique(group):
        mine = np.nonzero(group == part)[0]
        p = v[mine]
        if p[:, 2].min() > 1.42 or np.abs(p[:, 0].mean()) < .07:
            continue
        kind = 'side' + ('l' if p[:, 0].mean() > 0 else 'r')
        out = chain_weights(CHAINS[kind], p[:, 2], offset[f'hair_{kind}_01'], wide)
        # Rooted at the ear, so start each hair from the head at its own top.
        grip = smooth(p[:, 2].max() - .004, p[:, 2].max() - .05, p[:, 2])
        out[:, names.index('head')] += out[:, 0]
        out[:, 0] = 0.
        out *= grip[:, None]
        out[:, names.index('head')] += 1. - grip
        new[mine] = four(out)
        changed[mine] = grip > 0.
    return new, changed


def main():
    body, label = classify()
    strands = load('HuaYan_Lashes')
    names = list(body['names'])
    if strands['w'][:, list(strands['names']).index('head')].min() < 1.:
        raise ValueError('Expected every lash and fine hair on the head joint')
    rows = joints()
    wide = len(names) + len(rows)
    new, changed, share, kinds = body_weights(body, label, wide)
    fine, fine_changed = strand_weights(strands, names, wide)
    np.savez(WORK / 'weights.npz', body=new.astype('f4'), body_loose=changed, share=share.astype('f4'),
             strands=fine.astype('f4'), strands_loose=fine_changed, names=np.array(names + [r[0] for r in rows]))
    (WORK / 'joints.json').write_text(json.dumps(rows, indent=1), encoding='utf8')
    print('HERO weights', len(rows), 'joints,', int(changed.sum()), 'body and', int(fine_changed.sum()), 'strand vertices',
          sorted(kinds.values()))


if __name__ == '__main__':
    main()
