"""Hua Yan's acting clip: neutral, a blink, the eyes lead a turn, she weighs someone, thinks better of it, neutral.

    python -B slot.py blender hero_act.py -- --film act_keys --frames 0 42 80 104 140 168 200 235 285 315 360
    python -B slot.py blender hero_act.py -- --film act --step 2 --save

She is a fighter and calm, so little moves: narrow eyes, a chin that lifts, then a small smile that she keeps
to herself. Curves, blinks and the action come from face_act.py. The first and the last frame are the rest
pose, so the clip loops. Times are seconds, angles are degrees, a positive yaw turns to her left.
"""
import argparse
from math import pi
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import face_act
from face_act import FPS, blink, glide, jump
import face_keys
from face_shapes import LOOK
import hero_core as hc
import hero_marks as hm

SECONDS = 12.
NAME = f'A_{hc.STEM}_SecondThought'          # the name deliver.py and the lab look for
HEAD, GAZE = -21., -27.                 # she turns to her right, towards the portrait camera
CHAIN = {'spine_05': .08, 'neck_01': .24, 'neck_02': .28, 'head': .40}
BLINKS = (1.30, 2.72, 5.48, 9.36)
FLICKER = ((0., 0., 0.), (.70, .6, -.2), (1.05, 0., 0.), (3.95, .8, .4), (4.55, -.7, .2), (5.05, .4, -.3), (6.6, -.5, .4),
           (7.5, .5, -.2), (8.3, -.3, .3), (10.6, .4, 0.), (11.3, 0., 0.))


def perform():
    """All curves: joints as yaw, pitch and roll, and face shapes by name."""
    t = np.arange(int(FPS*SECONDS) + 1)/FPS
    breath = np.sin(2.*pi*t/4.)
    yaw = HEAD*glide(t, ((2.70, 0.), (3.62, 1.03), (4.1, 1.), (9.30, 1.), (10.45, 0.)))
    # The chin lifts while she weighs, drops with the second thought and settles.
    pitch = glide(t, ((2.70, 0.), (3.1, 1.4), (3.7, -.6), (4.6, -2.6), (5.35, -2.6), (6.25, 2.4), (7.3, 1.5), (9.2, 1.5),
                      (9.8, 2.2), (10.7, 0.)))
    roll = glide(t, ((5.45, 0.), (6.7, 2.6), (9.2, 2.2), (10.5, 0.)))
    joints = {name: (yaw*part, pitch*part, roll*part) for name, part in CHAIN.items()}
    joints['spine_05'] = (yaw*CHAIN['spine_05'], pitch*CHAIN['spine_05'] - .45*breath, roll*CHAIN['spine_05'])
    joints['neck_01'] = (joints['neck_01'][0], joints['neck_01'][1] + .37*breath, joints['neck_01'][2])
    for name, side in (('clavicle_l', 1.), ('clavicle_r', -1.)):
        joints[name] = (0.*t, 0.*t, -.45*side*breath)
    # The eyes go first both ways, and look down for a moment when she changes her mind.
    mark = jump(t, ((0., 0.), (2.44, .5*GAZE), (2.70, GAZE), (4.2, HEAD), (9.02, .4*HEAD), (9.24, 0.)))
    level = jump(t, ((0., 0.), (2.70, 1.2), (5.58, 9.), (6.35, .5), (9.24, 0.)), .06)
    look = mark - yaw + jump(t, [(a, b) for a, b, _ in FLICKER], .03)
    drop = level - .85*pitch + jump(t, [(a, c) for a, _, c in FLICKER], .03)
    shut = np.minimum(sum(blink(t, start) for start in BLINKS), 1.)
    weigh = glide(t, ((3.55, 0.), (4.35, 1.), (5.30, 1.), (5.75, 0.)))
    smile = glide(t, ((5.95, 0.), (7.15, 1.), (8.7, .92), (10.6, 0.)))
    warm = glide(t, ((6.25, 0.), (7.45, 1.), (8.9, .95), (10.5, 0.)))       # the lower lids follow the mouth a moment later
    ease = glide(t, ((5.50, 0.), (6.4, 1.), (9.0, .8), (10.6, 0.)))
    shapes = {'browInnerUp': .16*ease}
    pairs = {'browDown': .34*weigh, 'eyeSquint': .42*weigh + .62*warm, 'mouthPress': .22*weigh, 'cheekSquint': .45*warm,
             'mouthDimple': .10*smile, 'browOuterUp': .10*ease}
    for name, curve in pairs.items():
        for side in ('Left', 'Right'):
            shapes[name + side] = curve.copy()
    shapes['mouthSmileLeft'], shapes['mouthSmileRight'] = .30*smile, .48*smile          # a private smile sits on one side
    for side, sign in (('Left', 1.), ('Right', -1.)):
        shapes['eyeSquint' + side] *= 1. - shut
        shapes['eyeBlink' + side] = shut.copy()
        for way, amount in (('Out', look*sign), ('In', -look*sign), ('Down', drop), ('Up', -drop)):
            shapes[f'eyeLook{way}{side}'] = amount/LOOK[way]
        # A lid follows an eye that looks down.
        shapes['eyeBlink' + side] = np.maximum(shapes['eyeBlink' + side], .30*np.clip(drop/9., 0., 1.))
    shapes = {name: np.clip(curve, 0., 1.) for name, curve in shapes.items() if np.max(curve) > 1e-4}
    for curve in shapes.values():
        curve[[0, -1]] = 0.
    return joints, shapes


def open_stage(path=None):
    """The finished scene as the context that the shared tools expect."""
    bpy.ops.wm.open_mainfile(filepath=str(path or hc.HERE/'stage'/'25.blend'), load_ui=False, use_scripts=False)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    body, strands = (bpy.data.objects[f'{hc.STEM}_{part}'] for part in ('Body', 'Strands'))
    return core.Context(hm.PERSON, bpy.context.scene, body.users_collection[0], arm, body, None, strands)


def apply(ctx):
    """Write the action with a slot for the rig and one for the shapes of every part. Ends on frame 0."""
    scene = ctx.scene
    bpy.context.view_layer.update()
    joints, shapes = perform()
    missing = [name for name in joints if name not in ctx.arm.pose.bones]
    if missing:
        raise ValueError(f'No bones {missing}')
    keys = face_act.turned(ctx, joints)
    action = bpy.data.actions.new(NAME)
    action.use_fake_user = True
    strip = action.layers.new('Performance').strips.new(type='KEYFRAME')
    bag = face_act.slot(action, strip, ctx.arm, 'OBJECT')
    for name, curve in keys.items():
        ctx.arm.pose.bones[name].rotation_mode = 'QUATERNION'
        for k in range(4):
            face_act.channel(bag, f'pose.bones["{name}"].rotation_quaternion', k, curve[:, k])
    used = set()
    for obj in face_keys.wearers(ctx):
        blocks = obj.data.shape_keys
        bag = face_act.slot(action, strip, blocks, 'KEY')
        for name, curve in shapes.items():
            if name in blocks.key_blocks:
                face_act.channel(bag, f'key_blocks["{name}"].value', 0, curve)
                used.add(name)
    if set(shapes) - used:
        raise ValueError(f'No face shapes {sorted(set(shapes) - used)}')
    scene.render.fps, scene.render.fps_base = FPS, 1.
    scene.frame_start, scene.frame_end = 0, int(FPS*SECONDS)
    action.use_frame_range = action.use_cyclic = True
    action.frame_start, action.frame_end = scene.frame_start, scene.frame_end
    scene.frame_set(0)
    print('ACT', action.name, len(shapes), 'shapes', scene.frame_end + 1, 'frames', flush=True)
    return action


def film(ctx, folder, frames, pixels, samples, angle=-16., span=.40):
    """Frames from the portrait side at a fixed camera, in the light of the portrait."""
    import hero_views
    import studio
    hero_views.device()
    hero_views.quality(ctx.scene, samples, -.24, 1.08)
    hero_views.strip_light(False)
    out = core.REVIEW/folder/'25'
    out.mkdir(parents=True, exist_ok=True)
    for f in frames:
        ctx.scene.frame_set(f)
        studio.photo(ctx.scene, out/f'{f:04d}.png', (0., -.045, 1.495), 2., angle, 1.6, pixels, pixels, span)
    print('FILM', len(frames), 'frames', out, flush=True)


def main():
    import studio
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--film', default='act')
    ap.add_argument('--frames', type=int, nargs='*')
    ap.add_argument('--first', type=int, default=0)
    ap.add_argument('--last', type=int, default=int(FPS*SECONDS))
    ap.add_argument('--step', type=int, default=2)
    ap.add_argument('--angle', type=float, default=-16.)
    ap.add_argument('--span', type=float, default=.40)
    ap.add_argument('--pixels', type=int, default=720)
    ap.add_argument('--samples', type=int, default=24)
    ap.add_argument('--save', action='store_true', help='Write stage/25_act.blend with the action')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    studio.setup()
    ctx = open_stage()
    apply(ctx)
    if args.save:
        core.save(ctx, hc.HERE/'stage'/'25_act.blend')
    film(ctx, args.film, args.frames or range(args.first, args.last + 1, args.step), args.pixels, args.samples, args.angle, args.span)


if __name__ == '__main__':
    main()
