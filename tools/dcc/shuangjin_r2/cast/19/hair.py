"""19: the root of one short lock behind the ear comes up by .6 mm.

The face step leaves the skin at the ear a little further out than hair_groom.py knows it, so this root lay 1.34 mm deep, the only one of
this person past the 1 mm of the standard. Told by the place of its root. A new solve has it deep again, and the next build lifts it.
"""
import os

import numpy as np

import core

ROOT, NEAR, MOVE = (-95.22, 128.67, 49.98), .05, (-.56, -.28, -.14)     # mm, X to the left, Y back, Z up


def file(path):
    """Lift the root row in the groom file and return the new groom."""
    with np.load(path) as f:
        data = {k: f[k] for k in f.files}
    if 'lifted' in data:
        return data
    found = np.flatnonzero(np.linalg.norm(data['root']-np.array(ROOT), axis=1) < NEAR)
    if len(found) != 1:
        raise ValueError(f'19: {len(found)} cards root at {ROOT}, not one. The solve is another one, measure again')
    k = found[0]
    start = int(data['size'][:k].prod(1).sum())
    data['p'][start:start+data['size'][k, 1]] += np.array(MOVE, data['p'].dtype)
    data['lifted'] = np.array(1)
    part = path.with_name(f'{path.stem}.{os.getpid()}.part.npz')
    np.savez_compressed(part, **data)
    part.replace(path)      # Another build may be reading the old file.
    return data


def apply(ctx):
    import hair
    core.hook(7, 'hair').lay(ctx, file(hair.GROOM / f'{ctx.p.i:02d}.npz'))
    print('HAIR 19 one root lifted', flush=True)
