"""Update one arm or hanging prop in a packed Walk, preserving all other joint curves."""
import numpy as np

import core
import pose_clips


def key_walk(ctx, joint, angle):
    """Use the same walk as rig.paces, starting from the delivered stance every time."""
    import bpy
    from mathutils import Matrix
    import deliver

    action = bpy.data.actions[f'A_{core.stem(ctx.p)}_Walk']
    bag = action.layers[0].strips[0].channelbag(deliver.body_slot(action))
    path = f'pose.bones["{joint}"].rotation_quaternion'
    curves = {c.array_index: c for c in bag.fcurves if c.data_path == path}
    first, last = map(int, action.frame_range)
    frames = range(first, last + 1)
    if set(curves) != set(range(4)) or last <= first or any(
            [p.co.x for p in c.keyframe_points] != list(frames) for c in curves.values()):
        raise ValueError(f'Expected a quaternion on every frame of {action.name} for {joint}')

    stand = pose_clips.Stand(ctx)
    settings = ctx.settings('pose')['clips']['walk']
    i = stand.rig.ids[joint]
    basis = stand.rig.rest[i, :3, :3]
    for k, frame in enumerate(frames):
        t = (frame - first) % (last - first) / (last - first)
        if not angle(t):
            continue
        w = pose_clips.walk(stand, t, **settings)
        q = Matrix((basis.T @ w.turns[i] @ basis).tolist()).to_quaternion()
        keys = [curves[j].keyframe_points[k] for j in range(4)]
        if np.dot(q, [p.co.y for p in keys]) < 0.:
            q.negate()
        for p, value in zip(keys, q):
            p.co.y = value
    for curve in curves.values():
        curve.update()
