"""Pose one resident by goals: where the hips, feet, hands and eyes go. Joints follow by IK.

Everything starts from the delivered stance, so whatever a move leaves alone stays as approved.
Lengths are metres in armature space: +Z up, the person faces -Y, left is +X. Angles are degrees.
`ahead`, `out` and `up` in goals are measured from the person: ahead is -Y, out is towards that hand's own side.
"""
from dataclasses import dataclass, field, replace

import numpy as np

from person import Person
import pose_rig as maths
from pose_hand import SHAPES
from pose_rig import DIGITS, SIDES, Hand, turn, unit

X, Y, Z = np.eye(3)
SPINE = (('spine_01', .16), ('spine_02', .22), ('spine_03', .24), ('spine_04', .22), ('spine_05', .16))
NECK = (('neck_01', .28), ('neck_02', .28), ('head', .44))


def euler(pitch=0., lean=0., yaw=0.):
    """Forward bend, lean to the person's left and turn to the left, as one rotation."""
    return turn(Z, yaw) @ turn(Y, lean) @ turn(X, pitch)


def slerp(a, b, s):
    return maths.share_of(b @ a.T, s) @ a


def mixed(rows, seen_from):
    """The weighted mean of turns [(weight, rotation), ...], measured from one that is less than half a turn from all of them."""
    if len(rows) == 1:
        return rows[0][1]
    spun = np.zeros(3)
    for k, r in rows:
        q = maths.quaternion(r @ seen_from.T)
        size = np.linalg.norm(q[1:])
        spun += k * (2. * np.arctan2(size, q[0]) / max(size, 1e-12)) * q[1:]
    angle = np.linalg.norm(spun)
    return (turn(spun, np.degrees(angle)) if angle > 1e-9 else np.eye(3)) @ seen_from


@dataclass(frozen=True)
class Reach:
    """Where a hand goes. None everywhere means: as in the stance, carried by `space`.

    at: (out, ahead, up) of the middle of the palm. In `chest` space the origin is the middle between the shoulders and the
    unit is the length of the arm, so the same numbers fit any build. In `mouth`, `hips`, `floor` and `knee` space the
    unit is a metre, from the lips, the middle of the hip joints, the ground between the feet, or this side's knee.
    fingers, palm: the directions the fingers point and the palm faces, as (out, ahead, up).
    elbow: the direction the elbow points. grip: finger shape by name, 'own' for the stance's.
    """
    at: tuple = None
    fingers: tuple = None
    palm: tuple = None
    elbow: tuple = None
    space: str = 'chest'
    grip: object = 'own'
    curl: float = 1.
    shift: tuple = (0., 0., 0.)     # for the stance's own hand: moved by (out, ahead, up) metres in its space
    spin: tuple = (0., 0., 0.)      # and turned by (pitch, lean, yaw)
    fixed: tuple = None             # the whole motion of the hand from the bind pose, as 16 numbers, for a thing that already lies somewhere
    tool: tuple = None              # what `at` means instead of the palm: (place in the hand, direction in the hand, metres along it)


HOLD = Reach()                          # the stance's own hand, carried by the chest
HOLD_HIPS = Reach(space='hips')         # the same, carried by the hips: a hand on a belt or a sword
HOLD_FLOOR = Reach(space='floor')       # the same, fixed over the ground: a planted staff


@dataclass
class Pose:
    """One frame of goals."""
    hips: tuple = (0., 0., 0.)          # out to the left, ahead, up, in metres from the stance
    tilt: tuple = (0., 0., 0.)          # pitch, lean, yaw of the hips
    back: tuple = (0., 0., 0.)          # pitch, lean, yaw added over the spine
    head: tuple = (0., 0., 0.)          # pitch (down is positive), lean, yaw added over neck and head
    shrug: dict = field(default_factory=lambda: {'l': (0., 0.), 'r': (0., 0.)})     # shoulder up, forward
    hands: dict = field(default_factory=lambda: {'l': HOLD, 'r': HOLD})
    feet: dict = field(default_factory=lambda: {'l': (0., 0., 0.), 'r': (0., 0., 0.)})      # out left, ahead, up from the stance
    roll: dict = field(default_factory=lambda: {'l': (0., 0.), 'r': (0., 0.)})      # heel lift (toes stay), yaw to the left
    free: dict = field(default_factory=lambda: {'l': 0., 'r': 0.})                  # 1: the toes leave the ground with the foot
    knees: dict = field(default_factory=lambda: {'l': None, 'r': None})             # direction the knee points (out, ahead, up)
    swing: dict = field(default_factory=lambda: {'l': (0., 0.), 'r': (0., 0.)})     # upper arm and elbow forward, on top of the hand's goal
    lay: tuple = None               # (yaw, pitch, (out, ahead, up)): the finished figure turned about the hips and moved, for lying
    square: float = 0.              # 1 undoes the stance's own turn and lean of hips, back and neck, for lying straight
    ground: dict = field(default_factory=lambda: {'l': 1., 'r': 1.})                # while lying down: 1 keeps a foot on the floor, 0 lets it go with the body
    lag: tuple = (0., 0.)           # phase and size in degrees for loose ends


class Body:
    def __init__(self, person):
        self.person = p = person if isinstance(person, Person) else Person(person, cloth=False)
        self.rig = rig = p.start()
        self.names = rig.names
        self.helpers = [n for n in rig.names if n.startswith('aux_') and n not in rig.follow]
        w = rig.world().copy()
        self.stance = w
        self.unmove = np.linalg.inv(w)
        self.own = rig.turns.copy(), rig.moves.copy()
        posed = lambda n: w[rig.ids[n]][:3, :3] @ rig.at(n) + w[rig.ids[n]][:3, 3]
        self.at = {n: posed(n) for n in rig.names}
        self.hand = {t: Hand(rig, t) for t in 'lr'}
        self.palm = {t: h.point(.95, 0., .22) - h.wrist for t, h in self.hand.items()}      # middle of the palm from the wrist, bind
        self.arm = np.mean([np.linalg.norm(self.at[f'lowerarm_{t}'] - self.at[f'upperarm_{t}'])
                            + np.linalg.norm(self.at[f'hand_{t}'] - self.at[f'lowerarm_{t}']) for t in 'lr'])
        self.leg = np.mean([np.linalg.norm(self.at[f'calf_{t}'] - self.at[f'thigh_{t}'])
                            + np.linalg.norm(self.at[f'foot_{t}'] - self.at[f'calf_{t}']) for t in 'lr'])
        mouth = p.parts['Mouth'].posed(w)
        self.lips = np.array([mouth[:, 0].mean(), mouth[:, 1].min(), np.median(mouth[mouth[:, 1] < mouth[:, 1].min() + .012][:, 2])])
        self.feet = self._feet()
        self.centre = .5 * (self.at['foot_l'] + self.at['foot_r']) * (1., 1., 0.)
        self.rolls = {}                 # twist of each forearm in the frame before. Empty: take the smaller turn
        self._first_arms()
        self.rolls = {}
        self.knee = {}                  # where the stance's knees point, as (out, ahead, up)
        for t, f in self.feet.items():
            hip, k, ankle, _ = f['points']
            h = unit(k - .5 * (hip + ankle) + .06 * f['ahead'])
            self.knee[t] = float(SIDES[t] * h[0]), float(-h[1]), float(h[2])

    # ---------------------------------------------------------------- what stays from the stance

    def _feet(self):
        p, rig, w, out = self.person, self.rig, self.stance, {}
        body = p.parts['Body']
        skin = body.posed(w)
        for t in 'lr':
            points = [self.at[f'{k}_{t}'] for k in ('thigh', 'calf', 'foot', 'ball')]
            ahead = unit((points[3] - points[2]) * (1., 1., 0.))
            mine = (np.isin(body.ids, [rig.ids['foot_' + t], rig.ids['ball_' + t]]) * body.w).sum(axis=1) > .5
            sole = skin[mine & (skin[:, 2] < .012)]
            heel = float(max(.05, -((sole - points[2]) @ ahead).min())) if len(sole) else .058
            toe = float(max(.02, ((sole - points[3]) @ ahead).max())) if len(sole) else .06
            out[t] = dict(points=points, ahead=ahead, heel=heel, toe=toe,
                          upper=np.linalg.norm(points[1] - points[0]), lower=np.linalg.norm(points[2] - points[1]),
                          turned=[w[rig.ids[f'{k}_{t}']][:3, :3].copy() for k in ('thigh', 'calf', 'foot', 'ball')])
        return out

    def _first_arms(self):
        """How the stance's arms differ from what the solver gives for the same hand, so that it can return to them exactly."""
        rig, self.mend, self.elbow, self.roll_home = self.rig, {}, {}, {}
        for t in 'lr':
            sh, el, wr = (self.at[f'{k}_{t}'] for k in ('upperarm', 'lowerarm', 'hand'))
            self.elbow[t] = unit((el - sh) - unit(wr - sh) * ((el - sh) @ unit(wr - sh)))
            joints = [f'{k}_{t}' for k in ('upperarm', 'lowerarm', 'hand', 'lowerarm_twist_01', 'lowerarm_twist_02')]
            want = {j: rig.turns[rig.ids[j]].copy() for j in joints}
            goal = self.stance[rig.ids['hand_' + t]][:3, :3]
            found = []
            for full in (0., 360., -360.):          # the stance may have twisted the forearm the longer way round
                self.rolls = {t: full}
                self.arm_to(t, goal, wr, self.elbow[t])
                mend = {j: rig.turns[rig.ids[j]].T @ want[j] for j in joints if not j.startswith('hand')}
                found.append((sum(3. - np.trace(m) for m in mend.values()), self.rolls[t], mend))
                self.person.start()
            _, self.roll_home[t], self.mend[t] = min(found, key=lambda f: f[0])
            self.person.start()

    # ---------------------------------------------------------------- one frame

    def solve(self, pose):
        """Joint motions for a pose. Returns the rig, whose world() has them. self.short holds what could not be reached, in metres."""
        rig, self.short = self.person.start(), {}
        i = rig.ids['pelvis']
        about = euler(*pose.tilt)
        dx, ahead, up = pose.hips
        if pose.square > 0.:
            for name in ('pelvis', *(n for n, _ in SPINE + NECK)):
                rig.set(name, maths.share_of(rig.turns[rig.ids[name]], 1. - pose.square))
        rig.set('pelvis', about @ rig.turns[i], rig.moves[i] + (dx, -ahead, up))
        for name, share in SPINE:
            self.add(name, euler(*(share * a for a in pose.back)))
        for t, s in SIDES.items():
            lift, fore = pose.shrug[t]
            if lift or fore:
                self.add('clavicle_' + t, turn(Z, -s * fore) @ turn(Y, -s * lift))
        for name, share in NECK:
            self.add(name, euler(*(share * a for a in pose.head)))
        for t in 'lr':
            self.plant(t, pose.feet[t], *pose.roll[t], pose.free[t], pose.knees[t])
        for t in 'lr':
            self.take(t, pose.hands[t])
            upper, lower = pose.swing[t]
            if upper or lower:
                self.add('upperarm_' + t, turn(X, -upper))
                self.add('lowerarm_' + t, turn(X, -lower))
        phase, much = pose.lag
        for name in self.helpers if much else ():
            depth = int(name[-2:])
            a = much * np.sin(2. * np.pi * phase - .7 * depth - sum(map(ord, name[:-3])) % 7 * .23)
            self.add(name, turn(X, a) @ turn(Y, .4 * a))
        if pose.lay is not None:
            self.lay(*pose.lay)
            for t, stays in pose.ground.items():
                if stays > 0.:
                    joints = [rig.ids[f'{k}_{t}'] for k in ('thigh', 'calf', 'foot', 'ball')]
                    along = rig.turns[joints].copy()
                    self.plant(t, pose.feet[t], *pose.roll[t], pose.free[t], pose.knees[t])
                    for j, r in zip(joints, along):
                        rig.set(rig.names[j], slerp(r, rig.turns[j], stays))
        return rig

    def lay(self, yaw, pitch, shift):
        """Turn the whole figure about the middle of its hip joints, first back or forward, then on the spot, and move it."""
        rig = self.rig
        i = rig.ids['pelvis']
        m = rig.world()[i].copy()
        pivot = .5 * (rig.posed('thigh_l') + rig.posed('thigh_r'))
        g = turn(Z, yaw) @ turn(X, pitch)
        at = g @ (m[:3, :3] @ rig.head[i] + m[:3, 3] - pivot) + pivot + (shift[0], -shift[1], shift[2])
        rig.set('pelvis', g @ m[:3, :3], at - rig.head[i])

    def add(self, name, r):
        """Turn a joint further, about armature axes as the parent stands."""
        rig = self.rig
        i = rig.ids[name]
        above = rig.world()[rig.parent[i]][:3, :3]
        rig.set(name, above.T @ r @ above @ rig.turns[i])

    def plant(self, t, shift, pitch=0., yaw=0., free=0., knee=None):
        """A foot at its standing place plus a shift. A positive pitch lifts the heel over the ball, a negative one the toes."""
        rig, f = self.rig, self.feet[t]
        hip, k, ankle, toe = f['points']
        spin = turn(Z, yaw)
        ahead = spin @ f['ahead']
        axis = np.cross(ahead, (0., 0., -1.))
        tip = turn(axis, pitch)
        ball = ankle + spin @ (toe - ankle)
        pivot = ball * (1., 1., 0.) + (0., 0., toe[2]) if pitch > 0. else (ankle - f['heel'] * ahead) * (1., 1., 0.)
        goal = pivot + tip @ (ankle - pivot) + (shift[0], -shift[1], shift[2])
        start = rig.posed('thigh_' + t)
        if knee is None:
            hint = spin @ (k - .5 * (hip + ankle)) + .06 * ahead
        else:
            hint = np.array((SIDES[t] * knee[0], -knee[1], knee[2]))
        middle, end = maths.limb(start, goal, f['upper'], f['lower'], hint)
        thigh, calf, foot, toes = f['turned']
        # The thigh keeps its roll towards the knee's own plane, or cloth and kneecap would face elsewhere.
        a, b = maths.frame(k - hip, self._bow(hip, k, ankle, f)), maths.frame(middle - start, self._bow(start, middle, end, f, hint))
        rig.aim('thigh_' + t, b @ a.T @ thigh)
        a, b = maths.frame(ankle - k, self._bow(hip, k, ankle, f)), maths.frame(end - middle, self._bow(start, middle, end, f, hint))
        rig.aim('calf_' + t, b @ a.T @ calf)
        rig.aim('foot_' + t, tip @ spin @ foot)
        rig.aim('ball_' + t, (turn(axis, free * pitch) if pitch > 0. else tip) @ spin @ toes)
        self.short['foot_' + t] = float(np.linalg.norm(goal - end))

    @staticmethod
    def _bow(hip, knee, ankle, f, hint=None):
        """Where the knee points to. A nearly straight leg has no plane of its own and takes the hint."""
        way = unit(ankle - hip)
        off = (knee - hip) - way * ((knee - hip) @ way)
        size = np.linalg.norm(off)
        other = f['ahead'] if hint is None else hint
        other = unit(other - way * (other @ way))
        s = np.clip(size / .05, 0., 1.)
        return unit(s * off / max(size, 1e-9) + (1. - s) * other)

    def home(self, space, t):
        """The frame of a goal's space: origin, axes as columns (out, ahead, up) and length of the unit."""
        w, rig, s = self.rig.world(), self.rig, SIDES[t]
        axes = np.stack((s * X, -Y, Z), axis=1)
        if space == 'floor':
            return self.centre, axes, 1.
        joint = {'chest': 'spine_05', 'mouth': 'head', 'hips': 'pelvis', 'knee': 'thigh_' + t}[space]
        origin = {'chest': .5 * (self.at['upperarm_l'] + self.at['upperarm_r']), 'mouth': self.lips,
                  'hips': .5 * (self.at['thigh_l'] + self.at['thigh_r']), 'knee': self.at['calf_' + t]}[space]
        m = w[rig.ids[joint]] @ self.unmove[rig.ids[joint]]
        return m[:3, :3] @ origin + m[:3, 3], m[:3, :3] @ axes, self.arm if space == 'chest' else 1.

    def place(self, t, reach):
        """A goal as numbers in armature space now: wrist, hand rotation, elbow direction, how far it is from the stance's own."""
        rig, w = self.rig, self.rig.world()
        if reach.fixed is not None:
            m = np.reshape(reach.fixed, (4, 4))
            elbow = np.array(reach.elbow if reach.elbow is not None else (.5, -.3, -1.), 'd') * (SIDES[t], -1., 1.)
            return m[:3, :3] @ self.hand[t].wrist + m[:3, 3], m[:3, :3], unit(elbow), 1.
        if reach.at is None:
            joint = {'hips': 'pelvis', 'floor': 'root', 'chest': 'spine_05', 'knee': 'thigh_' + t, 'mouth': 'head'}[reach.space]
            m = w[rig.ids[joint]] @ self.unmove[rig.ids[joint]]
            r = m[:3, :3]
            out, ahead, up = reach.shift
            at = r @ (self.at['hand_' + t] + (SIDES[t] * out, -ahead, up)) + m[:3, 3]
            pitch, lean, yaw = reach.spin
            return at, r @ euler(pitch, SIDES[t] * lean, SIDES[t] * yaw) @ self.stance[rig.ids['hand_' + t]][:3, :3], r @ (
                self.elbow[t] if reach.elbow is None else unit(np.array((SIDES[t] * reach.elbow[0], -reach.elbow[1], reach.elbow[2])))), 0.
        origin, axes, size = self.home(reach.space, t)
        fingers, palm = axes @ np.array(reach.fingers, 'd'), axes @ np.array(reach.palm, 'd')
        goal = self.facing(t, fingers, palm)
        point = origin + axes @ (size * np.array(reach.at, 'd'))
        inside = self.palm[t]
        if reach.tool:
            hand = self.hand[t]
            inside = hand.point(*reach.tool[0]) + reach.tool[2] * hand.direction(*reach.tool[1]) - hand.wrist
        elbow = axes @ np.array(reach.elbow if reach.elbow is not None else (.5, -.3, -1.), 'd')
        return point - goal @ inside, goal, unit(elbow), 1.

    def facing(self, t, fingers, palm):
        """The rotation of a hand whose fingers and palm point these ways."""
        along = unit(fingers)
        palm = unit(palm - along * (palm @ along))
        return np.stack((along, SIDES[t] * np.cross(palm, along), palm), axis=1) @ self.hand[t].axes.T

    def take(self, t, reach):
        """reach: one Reach, or [(weight, Reach), ...] between keys."""
        rows = [(1., reach)] if isinstance(reach, Reach) else [r for r in reach if abs(r[0]) > 1e-9]
        found = [(k, *self.place(t, r)) for k, r in rows]
        wrist = sum(k * f for k, f, *_ in found)
        # Average the turns as seen from a hand at ease before the chest. From there every pose of a hand is less than half
        # a turn away, so the way between two keys never flips to the other side.
        _, axes, _ = self.home('chest', t)
        ease = self.facing(t, axes @ (-.35, .8, -.1), axes @ (-.8, -.1, -.5))
        goal = mixed([(k, r) for k, _, r, *_ in found], ease)
        elbow = sum(k * e for k, _, _, e, _ in found)
        own = 1. - np.clip(sum(k * far for k, _, _, _, far in found), 0., 1.)
        rig = self.rig
        self.short['hand_' + t] = self.arm_to(t, goal, wrist, elbow, .5, own)
        for j, r in self.mend[t].items():
            rig.set(j, rig.turns[rig.ids[j]] @ maths.share_of(r, own))
        rig.aim('hand_' + t, goal)
        self.fingers(t, rows)

    def arm_to(self, t, goal, wrist, elbow, share=.5, own=0.):
        """As pose_rig.arm, but the twist of the forearm goes on from the frame before instead of jumping by a full turn."""
        rig = self.rig
        sh, el, wr = (rig.at(f'{k}_{t}') for k in ('upperarm', 'lowerarm', 'hand'))
        start = rig.posed('upperarm_' + t)
        middle, end = maths.limb(start, np.asarray(wrist, 'd'), np.linalg.norm(el - sh), np.linalg.norm(wr - el), elbow)
        above = rig.rotation('clavicle_' + t)
        upper = maths.between(above @ (el - sh), middle - start) @ above
        rig.aim('upperarm_' + t, upper)
        lower = maths.between(upper @ (wr - el), end - middle) @ upper
        way = unit(end - middle)
        roll, _ = maths.split_twist(goal @ lower.T, way)
        near = self.rolls.get(t, self.roll_home[t] if own > .5 else 0.)
        roll += 360. * round((near - roll) / 360.)
        self.rolls[t] = roll
        rig.aim('lowerarm_' + t, turn(way, share * roll) @ lower)
        axis = unit(wr - el)
        for name, part in (('lowerarm_twist_01_', .33), ('lowerarm_twist_02_', .72)):
            rig.set(name + t, turn(axis, (part - share) * roll))
        rig.aim('hand_' + t, goal)
        return float(np.linalg.norm(end - wrist))

    def fingers(self, t, rows):
        rig, joints = self.rig, {}
        for k, r in rows:
            for name, rot in self.grip(t, r).items():
                joints.setdefault(name, []).append((k, rot))
        for name, parts in joints.items():
            rig.set(name, mixed(parts, np.eye(3)))

    def grip(self, t, reach):
        """Turns of all finger joints for a shape."""
        rig, hand, out = self.rig, self.hand[t], {}
        own = {j: self.own[0][rig.ids[j]] for d in DIGITS for j in hand.joints[d][0]}
        own.update({f'{d}_metacarpal_{t}': self.own[0][rig.ids[f'{d}_metacarpal_{t}']] for d in DIGITS if d != 'thumb'})
        if isinstance(reach.grip, str) and reach.grip == 'own':
            return own
        table = SHAPES[reach.grip] if isinstance(reach.grip, str) else {**SHAPES['rest'], **reach.grip}
        for d in DIGITS:
            chain, _ = hand.joints[d]
            axis, (a, b, c, e) = hand.flex_axis(d), np.array(table[d], 'd')
            k = reach.curl
            if d == 'thumb':
                turns = (turn(np.cross(hand.side, hand.palm), k * a) @ turn(np.cross(hand.side, hand.along), k * b), turn(axis, k * c), turn(axis, k * e))
            else:
                turns = (turn(np.cross(hand.along, hand.side), e) @ turn(axis, k * a), turn(axis, k * b), turn(axis, k * c))
                out[f'{d}_metacarpal_{t}'] = np.eye(3)
            out.update(zip(chain, turns))
        return out

    # ---------------------------------------------------------------- reading the result

    def world(self):
        return self.rig.world().copy()

    def palm_at(self, t):
        """Middle of the palm now."""
        m = self.rig.world()[self.rig.ids['hand_' + t]]
        return m[:3, :3] @ (self.hand[t].wrist + self.palm[t]) + m[:3, 3]
