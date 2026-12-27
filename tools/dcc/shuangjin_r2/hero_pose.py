"""Set face shapes on every part of Hua Yan in the open scene. Runs in Blender.

    hero_pose.shapes({'blink': 1., 'jawOpen': .4})

Short names stand for a pair or a group. Any full name of face_shapes works too.
"""
import bpy

SHORT = {
    'blink': ('eyeBlinkLeft', 'eyeBlinkRight'),
    'wide': ('eyeWideLeft', 'eyeWideRight'),
    'squint': ('eyeSquintLeft', 'eyeSquintRight'),
    'smile': ('mouthSmileLeft', 'mouthSmileRight'),
    'frown': ('mouthFrownLeft', 'mouthFrownRight'),
    'cheek': ('cheekSquintLeft', 'cheekSquintRight'),
    'brow': ('browDownLeft', 'browDownRight'),
    'jaw': ('jawOpen',),
    'funnel': ('mouthFunnel',),
    'pucker': ('mouthPucker',),
    'left': ('eyeLookOutLeft', 'eyeLookInRight'),
    'right': ('eyeLookInLeft', 'eyeLookOutRight'),
    'up': ('eyeLookUpLeft', 'eyeLookUpRight'),
    'down': ('eyeLookDownLeft', 'eyeLookDownRight'),
}


def shapes(values):
    """Return the face to rest, then set the given shapes. An unknown name is an error."""
    keyed = [o.data.shape_keys.key_blocks for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys]
    for blocks in keyed:
        for block in blocks:
            block.value = 0.
    for name, value in values.items():
        for full in SHORT.get(name, (name,)):
            hit = [blocks[full] for blocks in keyed if full in blocks]
            if not hit:
                raise ValueError(f'No face shape {full}')
            for block in hit:
                block.value = value


def names():
    """Shape names of each part, without the rest shape."""
    return {o.name: [b.name for b in o.data.shape_keys.key_blocks[1:]]
            for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys}
