"""Seat the watchman's two oxblood cord ends inside their bound tassel heads."""

import numpy as np

import rig_skin
import rig_weights


def apply(ctx):
    """Keep the belt knot and plates in place. Seat the two drops over the moving scales."""
    if ctx.p.i != 24:
        raise ValueError('Expected the packed R2 watchman')
    bones = [bone.name for bone in ctx.arm.data.bones]
    cloth, = rig_skin.gather(ctx, bones, ('Garments',))
    labels = rig_weights.names_of(cloth)
    cords = np.flatnonzero(labels == 'Oxblood cord tail')
    ends = np.flatnonzero(labels == 'Oxblood cord tassel')
    if (len(cords), len(ends)) != (122 + 92, 2 * 145):
        raise ValueError('Unexpected watchman cord topology')

    # costume_ties builds the longer drop first. Each cord has six points
    # per ring and two caps. Each tassel has eighteen points per row.
    weights = rig_skin.dense(cloth.ids, cloth.w, len(bones))
    edits = []
    for cord, end, lift in zip(np.split(cords, [122]), ends.reshape(2, 145), (.0055, .0086)):
        rings = cord[:-2].reshape(-1, 6)
        head = end[:54].reshape(3, 18)
        top, shoulder, neck = cloth.v[head].mean(axis=1)
        tip = cloth.v[rings[-1]].mean(axis=0)
        if np.linalg.norm(top - tip) > .003:
            raise ValueError('Expected the original cord at its tassel opening')
        # Carry the cap into the broad part of the binding. The two ends
        # used to follow different amounts of thigh rotation in the walk.
        # Ease into the head weights over the last six rings of each cord.
        ids = np.append(rings[-6:], cord[-1])
        blend = np.r_[np.repeat(np.arange(1, 7) / 6., 6), 1.][:, None]
        cloth.v[ids] += blend * (.25 * shoulder + .75 * neck - tip)
        grip = weights[head.ravel()].mean(axis=0)
        weights[ids] += blend * (grip - weights[ids])
        edits.extend(ids)
        # The shorter fringe passes a higher ridge of the right tasset.
        # Clear that ridge without moving the knot or flattening the scales.
        outward = lift * np.array([-.36, -.94, 0.])
        fade = np.clip((np.arange(len(rings)) - 1) / 6., 0., 1.)
        cloth.v[rings] += fade[:, None, None] * outward
        cloth.v[cord[-1]] += outward
        cloth.v[end] += outward

    # Preserve the packed group order and every unrelated weight.
    groups = cloth.obj.vertex_groups
    joints, values = rig_skin.sparse(weights[edits])
    for i, row, amounts in zip(edits, joints, values):
        vertex = cloth.obj.data.vertices[int(i)]
        for group in [g.group for g in vertex.groups]:
            groups[group].remove([int(i)])
        for joint, amount in zip(row, amounts):
            if amount:
                groups[bones[joint]].add([int(i)], float(amount), 'REPLACE')
    cloth.obj.data.vertices.foreach_set('co', cloth.v.astype('f').ravel())
    cloth.obj.data.update()
