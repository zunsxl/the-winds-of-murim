"""The rotations that bring each bind pose to one common A-pose, for a retargeter.

    solve(ctx)       one entry with its own check. check.py calls it and gathers retarget.json

The convention, the target directions and the limits are those of the first pass (retarget.py). Helper bones keep
their bind pose and follow their parents.
"""
import numpy as np

import core
import rig_skin as skins
from pose_rig import Rig, quaternion, turn

WRISTS, SMEAR = 5., .2                      # millimetres between the wrists, percent of stretched surface


def matrix(q):
    """Rotation of a [w, x, y, z] quaternion."""
    w, *xyz = np.asarray(q, 'd') / np.linalg.norm(q)
    return turn(xyz, 2. * np.degrees(np.arctan2(np.linalg.norm(xyz), w))) if np.linalg.norm(xyz) > 1e-12 else np.eye(3)


def solve(ctx, parts=None):
    rig = Rig.of(ctx.arm)
    world, drops = core.first_pass('retarget').targets(ctx.arm)
    bones = {}
    for name, goal in world.items():
        i = rig.ids[name]
        parent = rig.names[rig.parent[i]]
        rest, above = rig.rest[i][:3, :3], rig.rest[rig.parent[i]][:3, :3]
        delta = rest.T @ np.asarray(world.get(parent, np.eye(3))).T @ np.asarray(goal) @ rest
        values = {'delta': [round(float(k), 6) + 0. for k in quaternion(delta)],
                  'local': [round(float(k), 6) + 0. for k in quaternion(above.T @ rest @ delta)]}
        # Test the rounded numbers that go into the file.
        rig.set(name, rest @ matrix(values['delta']) @ rest.T)
        bones[name] = values
    parts = parts or skins.gather(ctx, rig.names, skins.SOLID)
    row = skins.motion(rig, parts, {'a_pose': rig.world()}, layers=False)['a_pose']
    height = lambda joint: [float(rig.posed(f'{joint}_{t}')[2]) for t in 'lr']
    wrist, ankle = height('hand'), height('foot')
    check = {'wrist_height_m': [round(k, 5) for k in wrist],
             'wrist_difference_mm': round(1000. * abs(wrist[0] - wrist[1]), 3),
             'ankle_difference_mm': round(1000. * abs(ankle[0] - ankle[1]), 3),
             'stretched_percent': row['stretched_percent'], 'abrupt_seam_mm': row['abrupt_seam_mm']}
    check['passed'] = check['wrist_difference_mm'] <= WRISTS and check['stretched_percent'] <= SMEAR
    return {'asset': core.stem(ctx.p), 'arm_drop_degrees': drops, 'bones': bones, 'check': check}


def convention():
    return core.first_pass('retarget').CONVENTION
