"""Use the project's humanoid bone axes, adjusted for each new rest posture."""
from functools import lru_cache
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

RIG = (Path(__file__).resolve().parents[3] / 'ArtSource' / 'Characters' /
       'CHAR_PeachVale_HuaYan' / 'rig' / 'SK_HuaYan.blend')


@lru_cache(maxsize=1)
def reference():
    # Only inspect joint transforms. No mesh, scene, driver or material is linked.
    with bpy.data.libraries.load(str(RIG)) as (src, dst):
        dst.armatures = src.armatures
    data, = dst.armatures
    try:
        out = {b.name: (b.parent.name if b.parent else None, b.matrix_local.copy())
               for b in data.bones}
    finally:
        bpy.data.armatures.remove(data)
    return out


def orient(f):
    ref = reference()
    if set(ref) != set(f.bones) or any(ref[k][0] != b[0] for k, b in f.bones.items()):
        raise RuntimeError('The project humanoid bone hierarchy has changed.')
    next_key = {'pelvis': 'spine_01', 'spine_05': 'neck_01', 'neck_01': 'neck_02',
                'neck_02': 'head'}
    for i in range(1, 5):
        next_key[f'spine_0{i}'] = f'spine_0{i + 1}'
    for suffix in ('_l', '_r'):
        for a, b in [('clavicle', 'upperarm'), ('upperarm', 'lowerarm'), ('lowerarm', 'hand'),
                     ('hand', 'middle_01'), ('thigh', 'calf'), ('calf', 'foot'), ('foot', 'ball')]:
            next_key[a + suffix] = b + suffix
        for base in ('index', 'middle', 'ring', 'pinky', 'thumb'):
            if base != 'thumb':
                next_key[base + '_metacarpal' + suffix] = base + '_01' + suffix
            for j in (1, 2):
                next_key[f'{base}_0{j}' + suffix] = f'{base}_0{j+1}' + suffix

    deltas = {}
    for key, tip in next_key.items():
        source = ref[tip][1].translation - ref[key][1].translation
        axis = Vector(f.bones[tip][1] - f.bones[key][1])
        deltas[key] = source.rotation_difference(axis).to_matrix()
    result = {}
    for key, (parent, position, _) in f.bones.items():
        align = key
        if '_twist_' in key or key.startswith('ball_') or '_03_' in key:
            align = parent
        elif key in ('ik_hand_l', 'ik_hand_r', 'ik_foot_l', 'ik_foot_r'):
            align = key[3:]
        elif key == 'ik_hand_gun':
            align = 'hand_r'
        basis = deltas.get(align, Matrix.Identity(3)) @ ref[key][1].to_3x3().normalized()
        result[key] = Matrix.Translation(position * f.p.height) @ basis.to_4x4()
    return result
