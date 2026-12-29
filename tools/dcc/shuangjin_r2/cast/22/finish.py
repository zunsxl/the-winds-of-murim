"""Gather the right sleeve behind the bell cord on the packed R2 attendant."""
import json

import numpy as np

import core
import pose_clips as clips
from pose_rig import Hand, frame, quaternion, turn


# Wrist in metres, fingers and palm in armature space. The thumb sits against
# the gold piping, the index and middle fingertips around the folded edge.
WRIST = np.array((.0537, -.297, 1.125))
FINGERS = (-.696, -.713, -.087)
PALM = (-.694, .699, -.176)
CURL = 5.8
CLIPS = ('Idle', 'Walk', 'Raise')


def _rotations(rig, joints):
    rig.world()  # The three hanging sleeve joints depend on the new forearm.
    for name in joints:
        i = rig.ids[name]
        basis = rig.rest[i, :3, :3]
        yield quaternion(basis.T @ rig.turns[i] @ basis)


def _key(action, joints, pose):
    """Replace just the left arm rotations. Keep the other packed curves intact."""
    import deliver

    bag = action.layers[0].strips[0].channelbag(deliver.body_slot(action))
    curves = {(c.data_path, c.array_index): c for c in bag.fcurves}
    first, last = map(int, action.frame_range)
    period = last - first
    frames = list(range(first, last + 1))
    tracks = [curves[f'pose.bones["{joint}"].rotation_quaternion', k] for joint in joints for k in range(4)]
    if last <= first or any([p.co.x for p in c.keyframe_points] != frames for c in tracks):
        raise ValueError(f'Expected a rotation on each frame of {action.name}')

    for i in range(len(frames)):
        phase = min(i, period - i)
        lifting = action.name.endswith('_Raise')
        if lifting and phase >= 15:
            continue  # Preserve the packed stress pose after the hand opens.
        rig = pose(i % period / period)
        rotations = np.array(list(_rotations(rig, joints)))
        original = np.array([c.keyframe_points[i].co.y for c in tracks]).reshape(-1, 4)
        rotations[(rotations * original).sum(axis=1) < 0.] *= -1
        if lifting and phase > 6:
            u = (phase - 6) / 9.
            rotations += u * u * (3. - 2. * u) * (original - rotations)
            rotations /= np.linalg.norm(rotations, axis=1, keepdims=True)
        for curve, value in zip(tracks, rotations.flat):
            curve.keyframe_points[i].co.y = value
    for curve in tracks:
        curve.update()


def apply(ctx):
    """Fit once to the delivered stance and carry the contact into the packed clips."""
    import bpy

    stand = clips.Stand(ctx)
    rig = stand.rig
    if ctx.p.i != 22 or not np.allclose(rig.posed('hand_l'), (.12, -.33, 1.15), atol=.0001):
        raise ValueError('Expected the original packed R2 attendant stance')

    hand = Hand(rig, 'l')
    orientation = frame(FINGERS, PALM) @ frame(hand.along, hand.palm).T
    clips._reach(rig, 'l', clips._limb(rig, 'l'), WRIST, orientation)
    # Swing the elbow about the shoulder-to-wrist line. This keeps the sleeve
    # clear of the tools at his left hip as the leg comes forward.
    swivel = turn(WRIST - rig.posed('upperarm_l'), 12.)
    rig.aim('upperarm_l', swivel @ rig.rotation('upperarm_l'))
    rig.aim('hand_l', orientation)
    axis = hand.flex_axis('index')
    relaxed = rig.turns[rig.ids['index_01_l']].copy()
    rig.set('index_01_l', turn(axis, CURL) @ relaxed)
    stand.turns = rig.turns.copy()
    sleeve = rig.ids['aux_sleeve_r_top_01']
    reference = np.linalg.inv(rig.world()[sleeve])

    def idle(t):
        # The cloth turns independently of the right wrist during the breath.
        w = clips.idle(stand, t)
        delta = w.world()[sleeve] @ reference
        clips._reach(w, 'l', clips._limb(w, 'l'), delta[:3, :3] @ WRIST + delta[:3, 3], delta[:3, :3] @ orientation)
        return w

    def raise_arms(t):
        # Ease out of the fold over the first six frames and gather it on return.
        w = clips.raised(stand, t, 'lr')
        u = min(1., min(t, 1. - t) / .08)
        w.set('index_01_l', turn(axis, CURL * (1. - u * u * (3. - 2. * u))) @ relaxed)
        return w

    joints = ['upperarm_l', 'lowerarm_l', 'hand_l', 'index_01_l']
    joints.extend(n for n in stand.helpers if n.startswith('aux_sleeve_l_'))
    walk = ctx.settings('pose')['clips']['walk']
    for name, pose in (('Idle', idle), ('Walk', lambda t: clips.walk(stand, t, **walk)), ('Raise', raise_arms)):
        _key(bpy.data.actions[f'A_{core.stem(ctx.p)}_{name}'], joints, pose)
    for joint, rotation in zip(joints, _rotations(stand.start(), joints)):
        ctx.arm.pose.bones[joint].rotation_quaternion = rotation
    ctx.arm['rests'] = json.dumps(['l'])  # Require thumb and two finger contacts in check.grips.
    bpy.context.view_layer.update()
