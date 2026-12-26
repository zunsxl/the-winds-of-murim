"""Press the porter's stray trouser studs back into the cloth. Runs inside Blender.

The sculpt carries a row of raised brass knobs down one leg. costume.py removes
them from the maps. This removes the lumps, so no shadow or outline is left.
"""
import numpy as np

from figure import step


# Centres measured on the brass texels of the source bake, with the radius of
# the cloth to relay around each knob. All in figure heights.
KNOBS = ((-.0861, -.0752, .3482, .0125), (-.0968, -.0727, .2882, .0125),
         (-.1088, -.0668, .2236, .0125), (-.0834, -.0422, .1664, .0135))


def flatten(f, v, tri):
    out = np.array(v, dtype='d')
    peak = 0.
    edges = np.unique(np.sort(np.vstack((tri[:, :2], tri[:, 1:], tri[:, ::2])), axis=1), axis=0)
    # The atlas splits vertices at its seams. Move coincident ones together.
    weld = np.unique(np.round(f.v, 6), axis=0, return_inverse=True)[1].ravel()
    for *centre, radius in KNOBS:
        far = np.linalg.norm(f.v - centre, axis=1)
        near = far < 1.5 * radius
        ids, local = np.unique(weld[near], return_inverse=True)
        slot = np.full(len(v), -1)
        slot[near] = local
        a, b = slot[edges[near[edges].all(axis=1)]].T
        a, b = np.r_[a, b], np.r_[b, a]
        n = len(ids)
        count = np.maximum(np.bincount(local, minlength=n), 1)
        p = np.stack([np.bincount(local, out[near, k], n) for k in range(3)], axis=1) / count[:, None]
        reach = np.bincount(local, far[near], n) / count
        links = np.bincount(a, minlength=n)
        # Stretch the surrounding cloth across the opening like a drumhead.
        free = (reach < radius) & (links > 0)
        flat = p.copy()
        for _ in range(900):
            mean = np.stack([np.bincount(a, flat[b, k], n) for k in range(3)], axis=1)
            flat[free] = mean[free] / links[free, None]
        t = step(radius, .8 * radius, reach)[:, None] * free[:, None]
        moved = p + t * (flat - p)
        peak = max(peak, float(np.linalg.norm(moved - p, axis=1).max()) * f.p.height * 1000)
        out[near] = moved[local]
    print('Pressed studs on', f.p.stem, 'peak mm', round(peak, 1), flush=True)
    return out.astype(np.asarray(v).dtype)
