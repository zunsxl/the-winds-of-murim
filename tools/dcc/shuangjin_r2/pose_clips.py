"""Short looping test clips made from the delivered stance: idle breathing, a walk and raised arms.

    make(ctx)        actions A_<stem>_Idle, A_<stem>_Walk and A_<stem>_Raise on the rig, 30 frames a second

They test skins and helper bones. They are not gameplay animation. Every clip
starts and ends on the same pose. Feet are solved by IK, so they stay planted.

cast/<NN>/pose.json may set "clips": {"walk": {"step": .5, "hold": true}, "raise": ["r"]}. A held prop stays in
its hand. "hold" keeps arms as they stand during the walk, for loads, long tools and hands that rest on something: true
for both, ["r"] for one. "on_hips": ["l"] lets a held hand go with the hips instead of the chest, for a hand that rests on
a sword at the belt; "idle": {"on_hips": ["l"]} does the same there. Nobody has it unless pose.json says so. "raise" names the
arms that rise, never one that holds something worn. "act": true adds the acting clip of face_act.py when the person is delivered.
"""
import bpy
import numpy as np

import core
import pose_rig as maths
from pose import influences
from pose_rig import Rig, turn

FPS = 30


def bend(w, joint, axis, angle):
    """Turn a joint further, about an armature axis."""
    i = w.ids[joint]
    w.set(joint, turn(axis, angle) @ w.turns[i])


def lag(w, helpers, t, much):
    """Let helper bones trail a little, so that loose ends move in a test clip."""
    for name in helpers:
        depth = int(name[-2:])
        phase = sum(map(ord, name[:-3])) % 7 * .23
        a = much * np.sin(2 * np.pi * t - .7 * depth - phase)
        w.set(name, turn((1., 0., 0.), a) @ turn((0., 1., 0.), .4 * a))


class Stand:
    """The delivered pose and the goals its feet must keep."""

    def __init__(self, ctx):
        self.rig = rig = Rig.of(ctx.arm).read(ctx.arm)
        self.turns, self.moves = rig.turns.copy(), rig.moves.copy()
        self.helpers = [n for n in rig.names if n.startswith('aux_')]
        self.legs, self.heel = {}, {}
        body, (ids, w) = core.vertices(ctx.body), influences(ctx.body, rig)
        for tail in 'lr':
            joints = [f'{k}_{tail}' for k in ('thigh', 'calf', 'foot', 'ball')]
            points = [rig.posed(j).copy() for j in joints]
            toe = points[3] - points[2]
            self.legs[tail] = joints, points, [rig.rotation(j).copy() for j in joints], \
                maths.unit((toe[0], toe[1], 0.)), np.linalg.norm(points[1] - points[0]), np.linalg.norm(points[2] - points[1])
            # The heel rolls over the back of this person's own shoe.
            mine = (np.isin(ids, [rig.ids['foot_' + tail], rig.ids['ball_' + tail]]) * w).sum(axis=1) > .5
            sole = rig.skin(body[mine], ids[mine], w[mine])
            sole = sole[sole[:, 2] < .012]
            self.heel[tail] = float(max(.05, -((sole - points[2]) @ self.legs[tail][3]).min())) if len(sole) else .058

    def start(self):
        self.rig.turns, self.rig.moves, self.rig.cache = self.turns.copy(), self.moves.copy(), None
        return self.rig

    def plant(self, tail, shift=(0., 0., 0.), pitch=0., free=0.):
        """Put a foot at its standing place plus a shift. A positive pitch lifts the heel over the ball.

        The toes stay flat on the ground. `free` lets them follow the foot once it has left it.
        """
        rig = self.rig
        (thigh, calf, foot, ball), (hip, knee, ankle, toe), turned, ahead, a, b = self.legs[tail]
        axis = np.cross(ahead, (0., 0., -1.))
        tip = turn(axis, pitch)
        pivot = toe if pitch > 0. else (ankle - self.heel[tail] * ahead) * (1., 1., 0.)
        goal = pivot + tip @ (ankle - pivot) + shift
        start = rig.posed(thigh)
        middle, end = maths.limb(start, goal, a, b, knee - .5 * (hip + ankle) + .06 * ahead)
        rig.aim(thigh, maths.between(knee - hip, middle - start) @ turned[0])
        rig.aim(calf, maths.between(ankle - knee, end - middle) @ turned[1])
        rig.aim(foot, tip @ turned[2])
        rig.aim(ball, (turn(axis, free * pitch) if pitch > 0. else tip) @ turned[3])
        return float(np.linalg.norm(goal - end))


def _limb(w, tail):
    """Where shoulder, elbow and wrist of an arm are now, and how they are turned."""
    return [(w.posed(k + '_' + tail).copy(), w.rotation(k + '_' + tail).copy()) for k in ('upperarm', 'lowerarm', 'hand')]


def _reach(w, tail, limb, goal, hand):
    """Bring the wrist of an arm to a place and its hand to an angle, with the elbow on its old side. limb: from _limb()."""
    (shoulder, upper), (elbow, lower), (wrist, _) = limb
    start = w.posed('upperarm_' + tail)
    middle, end = maths.limb(start, goal, np.linalg.norm(elbow - shoulder), np.linalg.norm(wrist - elbow), elbow - .5 * (shoulder + wrist))
    w.aim('upperarm_' + tail, maths.between(elbow - shoulder, middle - start) @ upper)
    w.aim('lowerarm_' + tail, maths.between(wrist - elbow, end - middle) @ lower)
    w.aim('hand_' + tail, hand)


def _at_hips(w, tails):
    """These arms as they are now, and the way back to the hips, for _with_hips()."""
    return [(tail, _limb(w, tail), np.linalg.inv(w.world()[w.ids['pelvis']])) for tail in tails]


def _with_hips(w, arms):
    """Give each hand of _at_hips() the place and angle to the hips again that it had then."""
    for tail, limb, back in arms:
        moved = w.world()[w.ids['pelvis']] @ back
        wrist, hand = limb[2]
        _reach(w, tail, limb, moved[:3, :3] @ wrist + moved[:3, 3], moved[:3, :3] @ hand)


def idle(stand, t, on_hips=()):
    """One breath, and the weight eased from one leg towards the other and back. on_hips: as in walk()."""
    w = stand.start()
    arms = _at_hips(w, on_hips)
    ease, breath = np.sin(2 * np.pi * t), .5 - .5 * np.cos(4 * np.pi * t)
    w.set('pelvis', move=w.moves[w.ids['pelvis']] + (.012 * ease, 0., -.002 * ease * ease))
    bend(w, 'pelvis', (0., 1., 0.), .7 * ease)
    for name, share in (('spine_01', -.35), ('spine_03', -.35)):
        bend(w, name, (0., 1., 0.), share * ease)
    bend(w, 'spine_04', (1., 0., 0.), -1.1 * breath)
    for tail, side in maths.SIDES.items():
        bend(w, 'clavicle_' + tail, (0., 1., 0.), -side * 1.3 * breath)
        bend(w, 'upperarm_' + tail, (0., 1., 0.), side * .9 * breath)
    bend(w, 'neck_01', (1., 0., 0.), .7 * breath)
    for tail in 'lr':
        stand.plant(tail)
    _with_hips(w, arms)
    lag(w, stand.helpers, t, .8)
    return w


def walk(stand, t, step=.46, hold=False, on_hips=()):
    """A walk on the spot at an easy pace. The planted foot slides back as the ground would.

    hold: True keeps both arms as they stand, ["r"] only the right one, the other swings. on_hips: arms among them whose hand keeps its
    place and angle to the pelvis.
    """
    still = 'lr' if hold is True else hold or ''
    w = stand.start()
    arms = _at_hips(w, on_hips)
    middle = .5 * (stand.legs['l'][1][2] + stand.legs['r'][1][2])
    long = sum(stand.legs['l'][4:])
    level = .5 * (w.posed('thigh_l') + w.posed('thigh_r'))[2] - middle[2]
    # Stand no higher than a leg can reach at the end of a step.
    drop = max(0., level - np.sqrt((.992 * long) ** 2 - (.5 * step) ** 2)) + .012
    sway = w.moves[w.ids['pelvis']]
    w.set('pelvis', move=(middle[0] - .5 * (w.at('foot_l') + w.at('foot_r'))[0] + .014 * np.sin(2 * np.pi * t), sway[1],
                          sway[2] - drop - .010 * np.cos(4 * np.pi * t)))
    swing = np.cos(2 * np.pi * t)                           # +1 when the left foot is furthest forward
    bend(w, 'pelvis', (0., 0., 1.), -4. * swing)
    for name in ('spine_01', 'spine_02', 'spine_03'):
        bend(w, name, (0., 0., 1.), 2.6 * swing)
    bend(w, 'neck_01', (0., 0., 1.), -2.6 * swing)
    for tail, phase in (('l', t), ('r', t + .5)):
        side, ankle, u = maths.SIDES[tail], stand.legs[tail][1][2], phase % 1.
        if u < .6:                                          # on the ground, moving back
            y, lift, free = -step / 2. + step * u / .6, 0., 0.
            pitch = -14. * max(0., 1. - u / .1) + 26. * max(0., (u - .40) / .2) ** 1.5
        else:
            q = (u - .6) / .4
            s = q * q * (3. - 2. * q)
            y, lift, free = step / 2. - step * s, .07 * np.sin(np.pi * q) ** 1.2, .6 * min(1., 4. * q)
            pitch = 26. * (1. - s) ** 1.6 - 14. * s ** 3
        stand.plant(tail, (middle[0] + side * .085 - ankle[0], middle[1] - ankle[1] + y, lift), pitch, free)
        if tail not in still:
            bend(w, 'upperarm_' + tail, (1., 0., 0.), side * 13. * swing)
            bend(w, 'lowerarm_' + tail, (1., 0., 0.), -5. + side * 5. * swing)
    _with_hips(w, arms)
    lag(w, stand.helpers, 2. * t, 4.)
    return w


def lift(stand, t, arms='lr', high=112.):
    """Raise the arms sideways to the height that work asks for, then lower them again."""
    w = stand.start()
    s = .5 - .5 * np.cos(2 * np.pi * t)
    s = s * s * (3. - 2. * s)
    for tail in arms:
        side = maths.SIDES[tail]
        now = w.world()[w.ids['lowerarm_' + tail]][:3, :3].copy()
        line = maths.unit(w.posed('lowerarm_' + tail) - w.posed('upperarm_' + tail))
        goal = maths.unit((side * np.sin(np.radians(high)), -.35, -np.cos(np.radians(high))))
        way = maths.turn(np.cross(line, goal), s * np.degrees(np.arccos(np.clip(line @ goal, -1., 1.))))
        bend(w, 'clavicle_' + tail, (0., 1., 0.), -side * 16. * s)
        upper = w.world()[w.ids['upperarm_' + tail]][:3, :3].copy()
        w.aim('upperarm_' + tail, way @ upper)
        w.aim('lowerarm_' + tail, way @ now)
    bend(w, 'head', (1., 0., 0.), -6. * s)
    lag(w, stand.helpers, t, 1.5)
    return w


def raised(stand, t, asked):
    """The Raise clip as pose.json asks for it: "raise": ["l", "r"], or {"together": metres} for one thing in both hands."""
    return lift_both(stand, t, asked['together']) if isinstance(asked, dict) else lift(stand, t, asked)


def lift_both(stand, t, height=.16):
    """Raise one thing that both hands hold, such as a tray, straight up and down again. The hands keep their distance and their angle, so it stays level."""
    w = stand.start()
    s = .5 - .5 * np.cos(2 * np.pi * t)
    s = s * s * (3. - 2. * s)
    for tail in 'lr':
        limb = _limb(w, tail)
        wrist, hand = limb[2]
        bend(w, 'clavicle_' + tail, (0., 1., 0.), -maths.SIDES[tail] * 4. * s)
        _reach(w, tail, limb, wrist + s * np.array((0., -.02, height)), hand)
    bend(w, 'head', (1., 0., 0.), -3. * s)
    lag(w, stand.helpers, t, 1.5)
    return w


def record(ctx, name, frames, shape):
    """One action with a key on every frame. The last frame repeats the first."""
    arm = ctx.arm
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    arm.animation_data_create().action = action = bpy.data.actions.new(name)
    action.use_fake_user = True
    before = {}
    for k in range(frames + 1):
        shape(k % frames / frames).write(arm)
        for b in arm.pose.bones:
            turned = b.rotation_mode == 'QUATERNION'
            q = b.rotation_quaternion.copy()
            if turned and b.name in before and q.dot(before[b.name]) < 0.:
                q.negate()
                b.rotation_quaternion = q
            before[b.name] = q
            b.keyframe_insert('rotation_quaternion', frame=k + 1)
            if b.name in ('pelvis', 'root'):
                b.keyframe_insert('location', frame=k + 1)
    arm.animation_data.action = None
    return action


def make(ctx):
    """Build the clips, then return the rig to its delivered stance."""
    asked = ctx.settings('pose').get('clips', {})
    stand = Stand(ctx)
    ctx.scene.render.fps, ctx.scene.render.fps_base = FPS, 1.
    stem = ctx.arm.children[0].name.rsplit('_', 1)[0] if ctx.arm.children else ctx.p.stem
    out = [record(ctx, f'A_{stem}_Idle', 120, lambda t: idle(stand, t, **asked.get('idle', {}))),
           record(ctx, f'A_{stem}_Walk', 34, lambda t: walk(stand, t, **asked.get('walk', {}))),
           record(ctx, f'A_{stem}_Raise', 75, lambda t: raised(stand, t, asked.get('raise', 'lr')))]
    stand.start().write(ctx.arm)
    bpy.context.view_layer.update()
    return out
