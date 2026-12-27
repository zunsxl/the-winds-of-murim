"""One unbroken performance for a face: watch, notice, doubt, recognise, speak, return.

    ctx = build.build(24); face_act.apply(ctx)
    python -B slot.py blender face_act.py -- --ids 24 --film act --step 10

apply() stores one action with a slot for the armature and one for the shape
keys of every part, a key on each frame. The first and the last frame are the
stance that the person already holds, so the clip loops and joins other work.
Numbers come from "act" in cast/<NN>/face.json. Angles are degrees, times are
seconds, positive yaw turns to the person's left and positive pitch looks down.
"""
import argparse
from math import pi
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import face_keys
from face_shapes import LOOK

FPS, SECONDS = 30, 12.
DEFAULT = {'name': 'Recognition', 'head': -23., 'gaze': -28., 'level': 2.5, 'warmth': 1., 'teeth': 1., 'lip': 1.}
# How the turn of the head is shared out along the spine, from the chest up.
CHAIN = {'spine_05': .08, 'neck_01': .24, 'neck_02': .28, 'head': .40}
BLINKS = (1.25, 2.66, 5.22, 8.02, 9.80)
# Tiny gaze jumps that keep a resting eye alive: time, yaw, pitch.
FLICKER = ((.0, 0., 0.), (.62, .7, -.3), (1.05, -.5, .2), (1.9, .3, .5), (3.72, 1.1, .7), (4.12, -.9, 1.2), (4.55, .6, -.6),
           (5.5, -.7, .3), (6.1, .5, -.4), (7.35, -.6, .4), (8.2, .8, .2), (9.0, -.4, -.3), (10.4, .5, .3), (11.1, 0., 0.))
SPEECH = 6.55                   # "You came back."
MOUTH = {                       # seconds after the first sound
    'jawOpen': ((-.45, 0.), (-.16, .10), (.02, .07), (.17, .11), (.30, .10), (.45, .33), (.58, .05), (.74, .04), (.90, .46),
                (1.10, .22), (1.42, 0.)),
    'mouthPucker': ((-.12, 0.), (.06, .34), (.18, .58), (.36, .06), (.44, 0.)),
    'mouthFunnel': ((-.06, 0.), (.17, .26), (.34, 0.)),
    'mouthLowerDown': ((.24, 0.), (.45, .45), (.57, 0.), (.76, 0.), (.90, .55), (1.12, .30), (1.40, 0.)),
    'mouthUpperUp': ((.26, 0.), (.45, .16), (.57, 0.), (.78, 0.), (.90, .22), (1.14, .08), (1.36, 0.)),
    'mouthStretch': ((.28, 0.), (.46, .22), (.58, 0.), (.78, 0.), (.92, .26), (1.30, 0.)),
    'mouthClose': ((.50, 0.), (.585, .05), (.74, .04), (.80, 0.)),
    'mouthPress': ((.50, 0.), (.60, .42), (.73, .46), (.80, 0.)),
    'mouthRollLower': ((.50, 0.), (.60, .20), (.73, .24), (.80, 0.)),
}


def glide(t, keys):
    """Rest at each value and travel between them without a jerk."""
    at, value = np.array(keys, 'd').T
    k = np.clip(np.searchsorted(at, t, 'right') - 1, 0, len(at) - 2)
    s = ((t - at[k])/(at[k + 1] - at[k])).clip(0., 1.)
    return value[k] + (value[k + 1] - value[k])*s**3*(10. - 15.*s + 6.*s*s)


def jump(t, keys, last=.045):
    """A gaze that jumps to each value and stays there."""
    out = np.full(len(t), keys[0][1], 'd')
    for (_, a), (start, b) in zip(keys, keys[1:]):
        out += (b - a)*glide(t, ((start, 0.), (start + last + .0016*abs(b - a), 1.)))
    return out


def blink(t, start):
    return glide(t, ((start, 0.), (start + .10, 1.), (start + .14, 1.), (start + .36, 0.)))


def perform(s):
    """All curves of the performance: joints as yaw, pitch and roll, and shapes by name."""
    t = np.arange(int(FPS*SECONDS) + 1)/FPS
    warm, both = s['warmth'], {}
    turn = s['head']
    breath = np.sin(2.*pi*t/4.)
    gasp = glide(t, ((4.95, 0.), (5.35, 1.), (6.3, .25), (6.5, .7), (7.7, 0.)))
    yaw = glide(t, ((2.60, 0.), (3.42, 1.04*turn), (3.95, turn), (6.4, turn), (7.6, 1.05*turn), (9.70, turn), (10.75, 0.)))
    pitch = glide(t, ((2.6, 0.), (3.0, 1.6), (3.5, .4), (4.3, 2.2), (4.9, 2.2), (5.45, -2.4), (6.45, -1.2), (7.05, .6), (7.45, 2.6),
                      (7.75, .8), (8.15, 3.4), (8.70, 2.4), (9.5, 2.0), (10.2, 1.8), (10.9, 0.)))
    roll = glide(t, ((3.6, 0.), (4.4, -1.6), (4.95, -1.6), (5.9, 3.2), (7.9, 2.6), (8.7, 5.0), (9.5, 4.4), (10.7, 0.)))
    sag = glide(t, ((5.0, 0.), (6.1, 1.), (9.7, 1.), (11.2, 0.)))
    joints = {name: (yaw*part, pitch*part, roll*part) for name, part in CHAIN.items()}
    joints['spine_05'] = (yaw*CHAIN['spine_05'], pitch*CHAIN['spine_05'] - .55*breath - .8*gasp, roll*CHAIN['spine_05'])
    # The head keeps level while the chest breathes.
    joints['neck_01'] = (joints['neck_01'][0], joints['neck_01'][1] + .45*breath + .7*gasp, joints['neck_01'][2])
    for name, side in (('clavicle_l', 1.), ('clavicle_r', -1.)):
        joints[name] = (0.*t, 0.*t, side*(-.55*breath - .8*gasp + 1.5*sag))
    # The eyes lead both ways and then hold their mark while the head catches up.
    mark = jump(t, ((0., 0.), (2.36, .55*s['gaze']), (2.62, s['gaze']), (9.52, .45*s['gaze']), (9.72, 0.)))
    level = jump(t, ((0., 0.), (2.62, s['level']), (9.60, 0.)))
    away = jump(t, [(a, b) for a, b, _ in FLICKER], .03)
    tip = jump(t, [(a, c) for a, _, c in FLICKER], .03)
    look, drop = mark - yaw + away, level - pitch*.85 + tip
    shut = sum(blink(t, start) for start in BLINKS)
    # Doubt narrows the eyes and brows, recognition opens them, warmth settles in the cheeks.
    doubt = glide(t, ((3.45, 0.), (4.05, 1.), (4.80, 1.), (5.20, 0.)))
    open_ = glide(t, ((4.88, 0.), (5.20, 1.), (5.75, .95), (6.5, .74), (8.2, .90), (9.4, .80), (10.7, 0.)))
    kind = glide(t, ((5.40, 0.), (6.25, .70), (6.60, .50), (7.75, .60), (8.40, 1.), (9.35, .92), (10.7, 0.)))*warm
    # Raised brows over a still mouth look like grief, and a smile under this scowl looks like a threat. So the
    # brows stay open while the smile grows. The eyes carry it: cheeks and lower lids rise and the upper lids stay up,
    # because a moustache hides the mouth and lowered upper lids look tired.
    inner = glide(t, ((4.88, 0.), (5.20, 1.), (5.75, .95), (6.5, .74), (7.9, .70), (8.6, .70), (9.4, .64), (10.7, 0.)))
    beam = glide(t, ((7.95, 0.), (8.55, 1.), (9.30, .85), (10.25, 0.)))*warm
    grin = beam*s['teeth']
    both['browDown'] = .70*doubt + .10*np.minimum(shut, 1.)
    both['eyeSquint'] = .55*doubt + .20*kind + .70*beam
    both['eyeWide'] = .60*glide(t, ((4.90, 0.), (5.14, 1.), (5.40, .9), (6.1, .15), (6.6, 0.))) + .30*beam
    both['browOuterUp'] = .72*open_
    both['cheekSquint'] = .70*kind + .30*beam
    both['mouthDimple'] = .18*kind + .20*beam
    both['mouthUpperUp'] = .16*grin
    both['mouthLowerDown'] = .10*grin
    both['mouthStretch'] = .34*beam
    both['mouthPress'] = .50*doubt
    both['noseSneer'] = .08*doubt
    lead = np.sign(turn) or 1.
    shapes = {'browInnerUp': inner, 'mouthFrownLeft': .25*doubt, 'mouthFrownRight': .25*doubt}
    for name, amount in both.items():
        for side in ('Left', 'Right'):
            shapes[name + side] = amount.copy()
    for side, sign in (('Left', 1.), ('Right', -1.)):               # nobody smiles evenly
        shapes['mouthSmile' + side] = kind*(.92 + .08*sign*lead)
        shapes['browOuterUp' + side] *= 1. + .25*sign*lead
        shapes['eyeBlink' + side] = np.minimum(shut, 1.)
        for way, amount in (('Out', look*sign), ('In', -look*sign), ('Down', drop), ('Up', -drop)):
            shapes[f'eyeLook{way}{side}'] = amount/LOOK[way]
    for name, keys in MOUTH.items():
        curve = glide(t - SPEECH, keys)*(s['lip'] if name in ('jawOpen', 'mouthLowerDown', 'mouthUpperUp') else 1.)
        for full in ((name,) if name in ('jawOpen', 'mouthPucker', 'mouthFunnel', 'mouthClose', 'mouthRollLower')
                     else (name + 'Left', name + 'Right')):
            shapes[full] = shapes.get(full, 0.) + curve
    shapes['jawOpen'] = shapes['jawOpen'] + .09*glide(t, ((4.98, 0.), (5.3, 1.), (5.9, .3), (6.1, 0.))) + .10*grin
    # Closed lids hide the wide eye, and a blink always shuts completely.
    for side in ('Left', 'Right'):
        for name in ('eyeWide', 'eyeSquint'):
            shapes[name + side] = shapes[name + side]*(1. - shapes['eyeBlink' + side])
    shapes = {name: np.clip(curve, 0., 1.) for name, curve in shapes.items() if np.max(curve) > 1e-4}
    for curve in shapes.values():
        curve[[0, -1]] = 0.
    return joints, shapes


def channel(bag, path, index, values, group=None):
    curve = bag.fcurves.new(path, index=index)
    n = len(values)
    curve.keyframe_points.add(n)
    curve.keyframe_points.foreach_set('co', np.column_stack((np.arange(n), values)).astype('f').ravel())
    curve.keyframe_points.foreach_set('interpolation', np.ones(n, 'i'))         # linear
    curve.update()
    return curve


def slot(action, strip, owner, kind):
    """Give one datablock its place in the action."""
    made = action.slots.new(id_type=kind, name=owner.name)
    data = owner.animation_data or owner.animation_data_create()
    data.action = action
    data.action_slot = made
    return strip.channelbag(made, ensure=True)


def turned(ctx, joints):
    """Local rotations that add the joint curves to the stance, in the world's directions."""
    bones = ctx.arm.pose.bones
    names = [b.name for b in ctx.arm.data.bones if b.name in joints]            # parents come first
    count = len(next(iter(joints.values()))[0])
    out = {name: np.empty((count, 4)) for name in names}
    stance = {name: bones[name].matrix.to_quaternion() for name in names}
    for f in range(count):
        spun = {}
        for name in names:
            yaw, pitch, roll = (np.radians(c[f]) for c in joints[name])
            here = Quaternion((0., 0., 1.), yaw) @ Quaternion((1., 0., 0.), pitch) @ Quaternion((0., 1., 0.), roll)
            parent = next((p.name for p in bones[name].parent_recursive if p.name in spun), None)
            spun[name] = (spun[parent] if parent else Quaternion()) @ here
            # The parent already carries its own turn, so only this joint's share is left for the local key.
            up = spun[parent] if parent else Quaternion()
            local = (up @ stance[name]).inverted() @ spun[name] @ stance[name]
            q = bones[name].rotation_quaternion @ local
            if f and q.dot(Quaternion(out[name][f - 1])) < 0.:
                q.negate()
            out[name][f] = q
    return out


def apply(ctx):
    """Write the action and leave the person on its first frame. Returns the action."""
    s = {**DEFAULT, **ctx.settings('face').get('act', {})}
    scene = ctx.scene
    bpy.context.view_layer.update()
    joints, shapes = perform(s)
    # The chain above keeps shares, so each joint adds its part to what its parent did.
    keys = turned(ctx, joints)
    action = bpy.data.actions.new(f"A_SJ2_{ctx.p.i:02d}_{s['name']}")
    action.use_fake_user = True
    strip = action.layers.new('Performance').strips.new(type='KEYFRAME')
    bag = slot(action, strip, ctx.arm, 'OBJECT')
    for name, curve in keys.items():
        ctx.arm.pose.bones[name].rotation_mode = 'QUATERNION'
        for k in range(4):
            channel(bag, f'pose.bones["{name}"].rotation_quaternion', k, curve[:, k])
    for obj in face_keys.wearers(ctx):
        blocks = obj.data.shape_keys
        bag = slot(action, strip, blocks, 'KEY')
        for name, curve in shapes.items():
            if name in blocks.key_blocks:
                channel(bag, f'key_blocks["{name}"].value', 0, curve)
    scene.render.fps, scene.render.fps_base = FPS, 1.
    scene.frame_start, scene.frame_end = 0, int(FPS*SECONDS)
    action.use_frame_range = True
    action.frame_start, action.frame_end = scene.frame_start, scene.frame_end
    action.use_cyclic = True
    scene.frame_set(0)
    ctx.notes['act'] = {'action': action.name, 'shapes': len(shapes), 'frames': scene.frame_end + 1}
    return action


def film(ctx, folder, frames, pixels=560, angle=0., span=.40, samples=16):
    """Render frames of the clip from one fixed camera at head height."""
    import studio
    import views
    scene = views.lights(ctx, samples)
    scene.view_settings.exposure = -.24
    scene.frame_set(0)
    aim = views.nose(ctx) + Vector((0., .04, -.012))
    out = core.REVIEW/folder/f'{ctx.p.i:02d}'
    out.mkdir(parents=True, exist_ok=True)
    for f in frames:
        scene.frame_set(f)
        studio.photo(scene, out/f'{f:04d}.png', aim, 2., angle, 1.2, pixels, pixels, span)
    return out


def main():
    import build
    import studio
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--only', nargs='+', default=None, help='Stages to build, all by default')
    ap.add_argument('--film', default='act', help='Subfolder of the review folder')
    ap.add_argument('--first', type=int, default=0)
    ap.add_argument('--last', type=int, default=int(FPS*SECONDS))
    ap.add_argument('--step', type=int, default=10)
    ap.add_argument('--angle', type=float, default=0.)
    ap.add_argument('--span', type=float, default=.40)
    ap.add_argument('--pixels', type=int, default=560)
    ap.add_argument('--save', type=Path, help='Folder for a .blend with the action')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    studio.setup()
    for i in args.ids:
        ctx = build.build(i, args.only)
        apply(ctx)
        print('ACT', i, ctx.notes['act'], flush=True)
        if args.save:
            core.save(ctx, args.save.resolve()/f'{i:02d}_act.blend')
        film(ctx, args.film, range(args.first, args.last + 1, args.step), args.pixels, args.angle, args.span)


if __name__ == '__main__':
    main()
