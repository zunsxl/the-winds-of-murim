"""Write the rotations that take every resident from the bind pose to one A-pose.

The sculpts were rigged as they stood, so their arms hang at different angles.
The bind poses stay as they are. This file only tells a retargeter how to line
the cast up. Run it on the finished native files, in any number of batches. The
batch that completes the cast writes retarget.json.
"""
import argparse
import json
from math import asin, atan2, degrees, radians, sin
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import studio
from figure import Figure, unit
from roster import PEOPLE
from tailoring import axis_turn, between
from verify import SMEAR, strain, structure

# Directions for the left side in armature space. X is mirrored on the right.
CLAVICLE = (.965, .23, -.13)
DROP = 45.
THIGH = (.07, -.03, -1.)
CALF = (.07, .11, -1.)
TOE_OUT = 6.
CONVENTION = {
    'space': 'Armature space in metres, Z up, the resident facing -Y, their left on +X. '
             'Right-handed.',
    'order': 'Quaternions are [w, x, y, z].',
    'delta': "Rotation in the bone's own bind frame, as in Blender's pose channels: "
             'posed_local = bind_local * delta.',
    'local': 'Resulting rotation relative to the posed parent bone. It replaces the bind '
             'rotation outright. Translations stay at bind.',
    'pose': f'Clavicles along {CLAVICLE}, straight arms {DROP:g} degrees below the horizontal '
            f'with palms as bound, thighs along {THIGH}, calves along {CALF}, soles flat and '
            f'toes {TOE_OUT:g} degrees out. Mirrored across X. Unlisted bones keep the bind pose.',
    'level': 'Two sculpted arms may differ in length. arm_drop_degrees is the angle that puts '
             'both wrists at the same height.',
}


def targets(arm):
    """Armature-space rotation of every listed bone, measured from its bind pose."""
    def at(name):
        return np.array(arm.data.bones[name].head_local)
    def length(tail):
        points = [at(k + tail) for k in ('upperarm', 'lowerarm', 'hand')]
        return sum(np.linalg.norm(b - a) for a, b in zip(points, points[1:]))
    reach = {tail: length(tail) for tail in ('_l', '_r')}
    # The shoulders end up level when both clavicles are equally long.
    rise = {tail: at('clavicle' + tail)[2] + unit(np.array(CLAVICLE))[2]
            * np.linalg.norm(at('upperarm' + tail) - at('clavicle' + tail)) for tail in reach}
    height = np.mean([rise[k] - reach[k] * sin(radians(DROP)) for k in reach])
    world, drops = {}, {}
    for side, tail in ((1., '_l'), (-1., '_r')):
        mirror = np.array([side, 1., 1.])
        drop = asin((rise[tail] - height) / reach[tail])
        drops[tail[1:]] = round(degrees(drop), 3)
        straight = np.array([np.cos(drop), 0., -np.sin(drop)])
        for bone, tip, way in (('clavicle', 'upperarm', np.array(CLAVICLE)),
                               ('upperarm', 'lowerarm', straight), ('lowerarm', 'hand', straight),
                               ('thigh', 'calf', np.array(THIGH)), ('calf', 'foot', np.array(CALF))):
            world[bone + tail] = between(at(tip + tail) - at(bone + tail), way * mirror)
        # Turn the foot about the vertical alone, so the sole stays flat.
        toe = at('ball' + tail) - at('foot' + tail)
        world['foot' + tail] = axis_turn((0., 0., 1.), side * TOE_OUT
                                         - degrees(atan2(toe[0], -toe[1])))
    return world, drops


def solve(p):
    file = studio.ART / 'rig' / (p.stem + '.blend')
    bpy.ops.wm.open_mainfile(filepath=str(file), load_ui=False, use_scripts=False)
    arm, _, body = structure(p, 'blend')
    for joint in arm.pose.bones:
        joint.matrix_basis = Matrix.Identity(4)
    world, drops = targets(arm)
    bones = {}
    for name, turn in world.items():
        bone = arm.data.bones[name]
        rest = bone.matrix_local.to_quaternion()
        above = Matrix(world.get(bone.parent.name, np.eye(3)).tolist()).to_quaternion()
        delta = rest.inverted() @ above.inverted() @ Matrix(turn.tolist()).to_quaternion() @ rest
        local = bone.parent.matrix_local.to_quaternion().inverted() @ rest @ delta
        joint = arm.pose.bones[name]
        joint.rotation_mode = 'QUATERNION'
        values = {}
        for key, q in (('delta', delta), ('local', local)):
            q.normalize()
            if q.w < 0.:
                q.negate()
            values[key] = [round(k, 6) + 0. for k in q]
        # Test the rounded numbers that go into the file.
        joint.rotation_quaternion = values['delta']
        bones[name] = values
    bpy.context.view_layer.update()
    wrist = [arm.pose.bones['hand' + tail].head for tail in ('_l', '_r')]
    ankle = [arm.pose.bones['foot' + tail].head for tail in ('_l', '_r')]
    stretch = strain(body)
    check = {'wrist_height_m': [round(w.z, 5) for w in wrist],
             'wrist_difference_mm': round(1000. * abs(wrist[0].z - wrist[1].z), 3),
             'ankle_difference_mm': round(1000. * abs(ankle[0].z - ankle[1].z), 3), **stretch}
    if check['wrist_difference_mm'] > 5. or stretch['stretched_percent'] > SMEAR['everyday']:
        raise ValueError(f'{p.stem} does not reach the common pose {check}')
    return {'asset': p.stem, 'arm_drop_degrees': drops, 'bones': bones, 'check': check}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ids', type=int, nargs='*')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    folder = studio.REVIEW / 'retarget'
    folder.mkdir(parents=True, exist_ok=True)
    for i in args.ids or range(1, 25):
        p = PEOPLE[i - 1]
        row = solve(p)
        (folder / (p.stem + '.json')).write_text(json.dumps(row, indent=2) + '\n', encoding='utf8')
        print('ALIGNED', p.stem, row['check'], flush=True)
    parts = [folder / (p.stem + '.json') for p in PEOPLE]
    if all(part.exists() for part in parts):
        data = {'convention': CONVENTION,
                'residents': [json.loads(part.read_text(encoding='utf8')) for part in parts]}
        (studio.ART / 'retarget.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
