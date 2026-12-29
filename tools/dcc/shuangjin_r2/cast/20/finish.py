"""Carry the ladle below a relaxed elbow and swing it clear of the shirt."""
from math import cos, pi

import numpy as np

import core
import pose_clips
from pose_rig import Rig, arm, turn

CLIPS = ('Idle', 'Walk', 'Raise')
JOINTS = ('upperarm_l', 'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_l')


def stance(w):
    # The packed elbow projects in front of the wrist. Give it space beside
    # the vest, towards the back (+Y), and let the closed fist turn with the
    # forearm. The fingers and ladle keep their hand-local transforms.
    hand = turn((1., 0., 0.), -32.) @ w.rotation('hand_l')
    return arm(w, 'l', hand, (.44, -.15, .946), (1.4, 1., 0.))


def angle(t):
    # The hand grazes the same fold on both passes. Ease out as it
    # approaches the hip, leaving the forward part of the swing alone.
    swing = cos(2. * pi * t)
    return -2. * max(0., 1. - ((swing - .3) / .9) ** 2) ** 2


def walk(w, t):
    pose_clips.bend(w, 'upperarm_l', (0., 1., 0.), angle(t))


def _key_arm(action, pose):
    """Replace just the ladle arm's five local rotations in the packed clip."""
    import deliver

    bag = action.layers[0].strips[0].channelbag(deliver.body_slot(action))
    curves = {(c.data_path, c.array_index): c for c in bag.fcurves}
    first, last = map(int, action.frame_range)
    frames = np.arange(first, last + 1)
    values = {name: [] for name in JOINTS}
    for frame in frames:
        w = pose((frame - first) % (last - first) / (last - first))
        for name, keys in values.items():
            q = pose_clips._quaternion(w, name)
            if keys and q.dot(keys[-1]) < 0.:
                q.negate()
            keys.append(q)
    for name, keys in values.items():
        path = f'pose.bones["{name}"].rotation_quaternion'
        for index, column in enumerate(np.asarray(keys).T):
            curve = curves[path, index]
            if not np.array_equal([p.co.x for p in curve.keyframe_points], frames):
                raise ValueError(f'Expected one key per frame for {name} in {action.name}')
            curve.keyframe_points.foreach_set('co', np.column_stack((frames, column)).astype('f').ravel())
            curve.update()


def apply(ctx):
    """Start from the original packed rig and derive every clip from its new stance."""
    import bpy

    w = Rig.of(ctx.arm).read(ctx.arm)
    stance(w)
    for name in JOINTS:
        ctx.arm.pose.bones[name].rotation_quaternion = pose_clips._quaternion(w, name)
    bpy.context.view_layer.update()
    stand = pose_clips.Stand(ctx)
    clips = ctx.settings('pose')['clips']
    poses = {
        'Idle': lambda t: pose_clips.idle(stand, t, **clips.get('idle', {})),
        'Walk': lambda t: pose_clips.walk(stand, t, **clips['walk']),
        'Raise': lambda t: pose_clips.raised(stand, t, clips['raise']),
    }
    for name, pose in poses.items():
        _key_arm(bpy.data.actions[f'A_{core.stem(ctx.p)}_{name}'], pose)
