"""Fit the folded handcloth to the fish seller's left hand in the packed rig."""
import numpy as np

from pose_rig import Hand, Rig, quaternion, turn


def fold(points):
    """Hand coordinates in mm, along the fingers, towards the thumb, out of the palm."""
    x, y, z = points.T
    # Undo the free overhang in pose_props._cloth. Keep the five layers,
    # their stagger, the turned edges and the slight puff under the thumb.
    a = x - 84.71
    sag = (8.5 * (np.maximum(0., abs(a) - 34.) / 32.) ** 2
           + 6. * (np.maximum(0., abs(y) - 30.) / 22.) ** 2
           + .6 * np.sin(.07 * a + .055 * y))
    # The little finger holds the side. The near edge clears the thumb base.
    # Turn the far edge up where the three bent fingers support it.
    along = 90. + .635 * a
    side = 7.63 + .925 * y
    height = (32. + 1.06 * (z + sag - 33.8)
              + 4.5 * (np.maximum(0., along - 99.) / 32.) ** 2
              - 1.45 * ((along - 92.) / 44.) ** 2 - .8 * ((side - 5.) / 44.) ** 2)
    return np.column_stack((along, side, height))


def apply(ctx, clips):
    import bpy
    import core
    import deliver

    rig = Rig.of(ctx.arm).read(ctx.arm)
    hand = Hand(rig, 'l')
    mesh = ctx.gear.data
    points = core.vertices(ctx.gear)
    held = np.empty(len(points), 'i')
    mesh.attributes['Held'].data.foreach_get('value', held)
    cloth = held == 1
    local = (points[cloth] - hand.wrist) @ hand.axes * 1000.
    if len(local) != 3230 or not np.isclose(np.ptp(local[:, 0]), 138.30, atol=.05):
        raise ValueError('Expected the packed fish seller handcloth')
    points[cloth] = hand.wrist + .001 * fold(local) @ hand.axes.T
    mesh.vertices.foreach_set('co', points.astype('f').ravel())
    mesh.update()

    # Keep the packed spread. Lower the knuckles and curl the last two
    # joints around the outer edge, with extra reach for the middle finger.
    rotations = {}
    for digit, knuckle in (('index', -7.3), ('middle', -6.12), ('ring', -7.1)):
        axis = hand.flex_axis(digit)
        for name, bend in zip(hand.joints[digit][0], (knuckle, 12., 21.)):
            i = rig.ids[name]
            basis = rig.rest[i, :3, :3]
            q = quaternion(basis.T @ turn(axis, bend) @ rig.turns[i] @ basis)
            ctx.arm.pose.bones[name].rotation_quaternion = q
            rotations[f'pose.bones["{name}"].rotation_quaternion'] = q

    # The cloth is rigid on hand_l throughout all three clips.
    for clip in clips:
        action = bpy.data.actions[f'A_{core.stem(ctx.p)}_{clip}']
        bag = action.layers[0].strips[0].channelbag(deliver.body_slot(action))
        curves = {(c.data_path, c.array_index): c for c in bag.fcurves}
        for path, rotation in rotations.items():
            for k, value in enumerate(rotation):
                curve = curves[path, k]
                for point in curve.keyframe_points:
                    point.co.y = value
                curve.update()
    bpy.context.view_layer.update()
