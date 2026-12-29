"""Seat the weaver's comb and let the pleats hang past the raised calf."""

import numpy as np

import rig_skin
import rig_weights


def _ease(t):
    t = np.clip(t, 0., 1.)
    return t * t * (3. - 2. * t)


def apply(ctx):
    """Fit the skirt and its sewn band together before the shared drape pass."""
    if ctx.p.i != 18:
        raise ValueError('Expected the packed R2 weaver')
    ctx.hook('comb').apply(ctx)
    bones = [bone.name for bone in ctx.arm.data.bones]
    cloth, = rig_skin.gather(ctx, bones, ('Garments',))
    labels = rig_weights.names_of(cloth)
    skirt = np.isin(labels, ('Pleated skirt', 'Pleated skirt hem band'))
    y, z = cloth.v[:, 1:].T
    # In bind metres, fade around the sides and up to the knee. A narrow
    # transition pinches the band where the leg swings back under the skirt.
    rear = skirt * _ease((y + .085) / .24)
    pull = .49 * rear * _ease((.58 - z) / .43)
    rows = np.flatnonzero(pull)
    if not len(rows):
        raise ValueError('Missing rear pleats')
    weights = rig_skin.dense(cloth.ids[rows], cloth.w[rows], len(bones))
    for side in 'lr':
        lower = [k for k, name in enumerate(bones)
                 if name.startswith('calf') and name.endswith('_' + side)]
        share = weights[:, lower] * pull[rows, None]
        weights[:, lower] -= share
        weights[:, bones.index('thigh_' + side)] += share.sum(axis=1)

    # Where the thigh would be a fifth influence, keep the calf's twist
    # share on its own calf so the other leg keeps its share of the hem.
    full = (weights > 0.).sum(axis=1) > 4
    for k, name in enumerate(bones):
        if name.startswith('calf_twist_'):
            weights[full, bones.index('calf_' + name[-1])] += weights[full, k]
            weights[full, k] = 0.
    ids, amounts = rig_skin.sparse(weights)

    # The lower edge now falls closer to the ankle. Allow room behind it.
    cloth.v[:, 1] += .029 * skirt * _ease(y / .13) * _ease((.58 - z) / .30)
    groups = cloth.obj.vertex_groups
    for i, joints, values in zip(rows.tolist(), ids, amounts):
        vertex = cloth.obj.data.vertices[i]
        for group in [g.group for g in vertex.groups]:
            groups[group].remove([i])
        for joint, weight in zip(joints, values):
            if weight:
                groups[bones[joint]].add([i], float(weight), 'REPLACE')
        vertex.co = cloth.v[i]
    cloth.obj.data.update()
