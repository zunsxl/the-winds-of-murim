"""Give the lower panels of a packed R2 rig room to follow the advancing knee.

Call apply(ctx) once after core.open_person on the delivered rig. The cast file
names the layers that move together, including any sewn-on trim. Coordinates
are bind metres, +X left, -Y forward. Each ramp runs from no effect to full
effect. Two ramps on Z can isolate the middle of a fold from both ends.
"""
import numpy as np

import rig_skin
import rig_weights


def _ramp(value, start, end):
    t = np.clip((value - start) / (end - start), 0., 1.)
    return t * t * (3. - 2. * t)


def _field(points, names, pieces, zones):
    """Signed share to transfer toward the nearer leg, and extra room in Y."""
    missing = set(pieces) - set(names)
    if missing or any(name.startswith('Trouser') for name in pieces):
        raise ValueError(f'Expected hanging cloth, check drape pieces {pieces}')
    x, y, z = points.T
    cloth = np.isin(names, pieces)
    pull, move = np.zeros(len(points)), np.zeros(len(points))
    for zone in zones:
        amount = cloth * _ramp(z, *zone['height'])
        if 'rise' in zone:
            amount *= _ramp(z, *zone['rise'])
        if 'depth' in zone:
            amount *= _ramp(y, *zone['depth'])
        # Blend across the centre. A hard left/right split tears a closed hem.
        across = np.clip((x - zone['centre_x']) / zone['half_width'], -1., 1.)
        pull += amount * across * zone['share']
        move += amount * zone.get('move_y', 0.)
    if not np.all(np.abs(pull) <= 1.):
        raise ValueError('Overlapping drape zones transfer more than the available weight')
    return pull, move


def _transfer(left, right, share):
    """Keep the pair's total and the packed rig's 1/1024 weight increments."""
    source = right.weight if share > 0. else left.weight
    change = round(1024 * source * share) / 1024
    left.weight += change
    right.weight -= change


def apply(ctx):
    rules = ctx.settings('drape')
    if not rules:
        return
    joints = [bone.name for bone in ctx.arm.data.bones]
    part, = rig_skin.gather(ctx, joints, ('Garments',))
    pull, move = _field(part.v, rig_weights.names_of(part), **rules)
    obj = part.obj
    pairs = [(obj.vertex_groups[bone + '_l'].index, obj.vertex_groups[bone + '_r'].index)
             for bone in ('thigh', 'calf')]
    # Change only influences already present. This preserves twists, waist
    # attachments and the four-joint budget even where a panel meets a seam.
    for i in np.flatnonzero(pull):
        groups = {g.group: g for g in obj.data.vertices[int(i)].groups}
        for left, right in pairs:
            if left in groups and right in groups:
                _transfer(groups[left], groups[right], pull[i])
    if move.any():
        part.v[:, 1] += move
        obj.data.vertices.foreach_set('co', part.v.astype('f').ravel())
    obj.data.update()
