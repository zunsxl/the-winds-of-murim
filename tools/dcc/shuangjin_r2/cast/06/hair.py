"""06: leaves out the hairs that ended up wholly under his skin.

The solver works on the earlier clay. The skin beside his left ear is smoothed afterwards ("mend" in face.json) and lies a little
higher there, so that a baby hair or two vanish under it. Nobody sees them, but the standard counts them as buried.
"""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import core
import hair_refit

UNDER = -.15        # mm: a card whose every point lies deeper is hidden
MOST = 4            # more would mean that the groom no longer fits the head
CARD, POINT = ('size', 'dye', 'root', 'layer', 'rank', 'tag'), ('p', 'n', 'uv')      # one row per card, one row per point


def apply(ctx):
    mesh = ctx.body.data
    mesh.calc_loop_triangles()
    tree = BVHTree.FromPolygons(core.vertices(ctx.body).tolist(), [t.vertices[:] for t in mesh.loop_triangles], all_triangles=True)

    def change(data):
        size = data['size'].prod(axis=1)
        first = np.r_[0, np.cumsum(size)[:-1]]
        gap = np.empty(size.sum())
        for k, point in enumerate(data['nose'] + data['p'] * .001):
            near, normal, _, far = tree.find_nearest(Vector(point))
            gap[k] = 1000. * far * (1. if normal.dot(Vector(point) - near) >= 0. else -1.)
        hidden = np.maximum.reduceat(gap, first) < UNDER
        if not hidden.any():
            return None
        if hidden.sum() > MOST:
            raise ValueError(f'06: {hidden.sum()} cards lie under the skin. The groom does not fit the head')
        print(f'HAIR 06 leaves out {hidden.sum()} hidden cards at {np.round(data["root"][hidden], 1).tolist()}', flush=True)
        stay = np.repeat(~hidden, size)
        return {**data, **{k: data[k][~hidden] for k in CARD}, **{k: data[k][stay] for k in POINT}}

    hair_refit.lay_again(ctx, change)
