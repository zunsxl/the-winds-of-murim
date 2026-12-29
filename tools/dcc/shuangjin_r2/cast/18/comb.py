"""Seat the weaver's timber comb in the bun on the packed R2 head."""

import numpy as np

import rig_skin
import rig_weights


def apply(ctx):
    """Move the back and all thirteen teeth together, leaving both pins alone."""
    if ctx.p.i != 18:
        raise ValueError('Expected the packed R2 weaver')
    bones = [bone.name for bone in ctx.arm.data.bones]
    gear, = rig_skin.gather(ctx, bones, ('Equipment',))
    island = rig_weights.label(len(gear.v), rig_skin.edges(gear.tri))
    # The two pins have separate shafts and finials. Only the arched back
    # and the short teeth belong to the comb, all rigidly bound to the head.
    high = np.unique(island[gear.v[:, 2] > 1.47])
    sizes = np.bincount(island)[high]
    if sorted(sizes) != [32] * 13 + [40, 40, 86, 86, 330]:
        raise ValueError('Expected a comb and two hairpins')
    rows = np.flatnonzero(np.isin(island, high[np.isin(sizes, [32, 330])]))
    if not np.all((gear.ids[rows, 0] == bones.index('head')) & (gear.w[rows, 0] == 1.)):
        raise ValueError('Expected rigid head weights on the comb')

    # The pivot is at the middle tooth tip. Lean the teeth into the bun
    # between the pins, keeping the crest just proud of the hair cards.
    pitch, roll = np.radians([15., -12.])
    c, s = np.cos(pitch), np.sin(pitch)
    across = np.array([[1., 0., 0.], [0., c, -s], [0., s, c]])
    c, s = np.cos(roll), np.sin(roll)
    turn = np.array([[c, 0., s], [0., 1., 0.], [-s, 0., c]]) @ across
    pivot = np.array([-.060, .068, 1.562])
    seat = np.array([-.005, .079, 1.588])
    mesh = gear.obj.data
    for i, point in zip(rows.tolist(), (gear.v[rows] - pivot) @ turn.T + seat):
        mesh.vertices[i].co = point
    mesh.update()
