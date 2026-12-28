"""Even out the silk behind her right armpit once its weights have settled. It folded there into a dark cut a hand's breadth long."""
import numpy as np

from garment import step
import rig_skin as skins
from rig_weights import names_of

AT, NEAR, FAR, ROUNDS = (-.190, .025, 1.090), .06, .12, 40        # metres in the bind pose, and how often neighbours are averaged


def weigh(ctx, rig, parts):
    cloth = next(p for p in parts if p.name == 'Garments')
    rows = np.flatnonzero(names_of(cloth) == 'Silk jacket')
    place = np.full(len(cloth.v), -1)
    place[rows] = np.arange(len(rows))
    a, b = place[skins.edges(cloth.tri[(place[cloth.tri] >= 0).all(axis=1)])].T
    count = np.maximum(np.bincount(np.r_[a, b], minlength=len(rows)), 1)[:, None]
    much = .6 * step(FAR, NEAR, np.linalg.norm(cloth.v[rows] - AT, axis=1))[:, None]
    table = skins.dense(cloth.ids[rows], cloth.w[rows], len(rig.names))
    for _ in range(ROUNDS):
        total = np.zeros_like(table)
        np.add.at(total, a, table[b])
        np.add.at(total, b, table[a])
        table += much * (total / count - table)
    mine = much[:, 0] > 0.
    cloth.ids[rows[mine]], cloth.w[rows[mine]] = skins.sparse(table[mine])
    print(f'ARMPIT Silk jacket: weights of {int(mine.sum())} points evened out', flush=True)
