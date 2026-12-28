"""Calmer dyes and wear for the new garments and props, as "finish" in surface.json says, and quiet trouser seams."""
import numpy as np

import setin_dye

# Where each leg lies on the fold tile: U of its seam, scale along U, slant of V, lowest V, in tens of centimetres.
# A hollow of the tile used to end at the seam and looked like a dark patch with a hard edge.
LEGS = {'Trouser leg_l': (1.433, 1.0617, 0.0173, 5.774),
        'Trouser leg_r': (1.326, 1.0658, 0.015, 5.965)}


def dress(ctx):
    from surface import pieces
    obj = ctx.object('Garments')
    if 'finish' not in obj.data:
        mesh = obj.data
        names, piece = pieces(obj)
        corner = np.empty(len(mesh.loops), 'i')
        mesh.loops.foreach_get('vertex_index', corner)
        at = np.empty(2 * len(mesh.loops), 'f')
        layer = mesh.uv_layers['Detail'].uv
        layer.foreach_get('vector', at)
        at = at.reshape(-1, 2)
        for name, (u, scale, slant, v) in LEGS.items():
            k = np.flatnonzero(piece[corner] == names.index(name))
            run, low = at[k, 0] - at[k, 0].min(), at[k, 1].min()
            at[k] = np.stack((u + run * scale, v + at[k, 1] - low + run * slant), 1)
        layer.foreach_set('vector', at.ravel())
    setin_dye.dress(ctx)
