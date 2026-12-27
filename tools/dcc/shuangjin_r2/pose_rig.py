"""Joint maths for the shared 89-joint rig: goals in armature space, limbs by IK.

Every joint holds one rotation in the armature's own axes, applied after its
parent. W is the 4x4 motion of a joint from the bind pose, so a skinned point
moves by the weighted sum of W @ point. Metres, Z up, facing -Y, left on +X.
"""
import json
from math import acos, atan2, cos, degrees, pi, radians, sin

import numpy as np

SIDES = {'l': 1., 'r': -1.}
DIGITS = ('thumb', 'index', 'middle', 'ring', 'pinky')
SPINE = ('spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05')


def unit(v):
    v = np.asarray(v, dtype='d')
    return v / max(np.linalg.norm(v), 1e-12)


def turn(axis, angle):
    """Rotation matrix about an axis, in degrees."""
    x, y, z = unit(axis)
    c, s = cos(radians(angle)), sin(radians(angle))
    k = np.array([[0., -z, y], [z, 0., -x], [-y, x, 0.]])
    return np.eye(3) * c + s * k + (1. - c) * np.outer((x, y, z), (x, y, z))


def between(a, b):
    """Shortest rotation that takes direction a to direction b."""
    a, b = unit(a), unit(b)
    w = np.cross(a, b)
    s, c = np.linalg.norm(w), float(a @ b)
    if s < 1e-9:
        if c > 0.:
            return np.eye(3)
        w = np.cross(a, (1., 0., 0.) if abs(a[0]) < .9 else (0., 1., 0.))
        return turn(w, 180.)
    return turn(w, degrees(atan2(s, c)))


def frame(first, second):
    """Orthonormal columns: first, second made square to it, and their cross product."""
    a = unit(first)
    b = unit(np.asarray(second, dtype='d') - a * (a @ np.asarray(second, dtype='d')))
    return np.stack((a, b, np.cross(a, b)), axis=1)


def split_twist(r, axis):
    """Angle in degrees of the part of r that spins about axis, and the swing left over."""
    axis = unit(axis)
    q = quaternion(r)
    angle = 2. * atan2(float(q[1:] @ axis), q[0])
    angle = (angle + pi) % (2. * pi) - pi
    return degrees(angle), r @ turn(axis, -degrees(angle))


def quaternion(r):
    """[w, x, y, z] of a rotation matrix."""
    t = np.trace(r)
    q = np.array([1. + t, 1. + 2. * r[0, 0] - t, 1. + 2. * r[1, 1] - t, 1. + 2. * r[2, 2] - t]) * .25
    k = int(np.argmax(q))
    v = np.sqrt(max(q[k], 1e-20))
    f = .25 / v
    out = [np.array([v, f * (r[2, 1] - r[1, 2]), f * (r[0, 2] - r[2, 0]), f * (r[1, 0] - r[0, 1])]),
           np.array([f * (r[2, 1] - r[1, 2]), v, f * (r[0, 1] + r[1, 0]), f * (r[0, 2] + r[2, 0])]),
           np.array([f * (r[0, 2] - r[2, 0]), f * (r[0, 1] + r[1, 0]), v, f * (r[1, 2] + r[2, 1])]),
           np.array([f * (r[1, 0] - r[0, 1]), f * (r[0, 2] + r[2, 0]), f * (r[1, 2] + r[2, 1]), v])][k]
    out /= np.linalg.norm(out)
    return out if out[0] >= 0. else -out


def share_of(r, k):
    """The same turn, but only a share of it."""
    q = quaternion(r)
    size = np.linalg.norm(q[1:])
    return turn(q[1:], k * degrees(2. * atan2(size, q[0]))) if size > 1e-9 else np.eye(3)


def hanging(r, down, way, share=1.):
    """The rotation that lets cloth on a joint hang straight down.

    r: rotation of the joint. down, way: at rest, where the cloth hangs to and where the limb points. The cloth first
    turns about the limb, then in its own plane by the share. On an upright limb there is no telling which way to turn
    about it, so that fades.
    """
    ground, limb = np.array([0., 0., -1.]), r @ way
    want, have = ground - limb * (limb @ ground), r @ down
    have = have - limb * (limb @ have)
    angle = degrees(atan2(limb @ np.cross(have, want), have @ want))
    sure = np.clip((np.linalg.norm(want) - .12) / .33, 0., 1.)
    about = turn(limb, sure * sure * (3. - 2. * sure) * angle)
    return share_of(between(about @ r @ down, ground), share) @ about @ r


class Rig:
    """The joints of one armature with an editable pose. Needs no Blender once built.

    `follow` maps a helper bone to (joint, share): it takes that share of the joint's own turn, about its own head.
    With (joint, share, down, way) the joint is its parent, and it keeps cloth hanging down instead, see hanging(). There a
    share of 0 still lets the cloth slip round the limb.
    """

    def __init__(self, names, parents, rest, follow=None):
        self.follow = dict(follow or {})
        self.names = list(names)
        self.ids = {n: i for i, n in enumerate(self.names)}
        self.parent = [self.ids.get(p, -1) if p else -1 for p in parents]
        self.rest = np.asarray(rest, dtype='d')
        self.head = self.rest[:, :3, 3]
        self.order = sorted(range(len(self.names)), key=self.depth)
        self.reset()

    @classmethod
    def of(cls, arm):
        bones = arm.data.bones
        return cls([b.name for b in bones], [b.parent.name if b.parent else '' for b in bones],
                   [np.array(b.matrix_local) for b in bones], json.loads(arm.get('follow', '{}')))

    def twin(self):
        """The same joints at rest."""
        return Rig(self.names, [self.names[k] if k >= 0 else '' for k in self.parent], self.rest, self.follow)

    def depth(self, i):
        n = 0
        while self.parent[i] >= 0:
            i, n = self.parent[i], n + 1
        return n

    def reset(self):
        self.turns = np.tile(np.eye(3), (len(self.names), 1, 1))
        self.moves = np.zeros((len(self.names), 3))
        self.cache = None

    def at(self, name):
        return self.head[self.ids[name]]

    def set(self, name, r=None, move=None):
        i = self.ids[name]
        if r is not None:
            self.turns[i] = r
        if move is not None:
            self.moves[i] = move
        self.cache = None

    def world(self):
        if self.cache is None:
            hung = {}
            for name, (joint, share, *cloth) in self.follow.items():
                if cloth:
                    hung[self.ids[name]] = share, *(np.array(k, 'd') for k in cloth)
                else:
                    self.turns[self.ids[name]] = share_of(self.turns[self.ids[joint]], share)
            w = np.tile(np.eye(4), (len(self.names), 1, 1))
            for i in self.order:
                if i in hung:
                    share, down, way = hung[i]
                    above = w[self.parent[i]][:3, :3]
                    self.turns[i] = above.T @ hanging(above, down, way, share)
                m = np.eye(4)
                m[:3, :3] = self.turns[i]
                m[:3, 3] = self.head[i] + self.moves[i] - self.turns[i] @ self.head[i]
                w[i] = w[self.parent[i]] @ m if self.parent[i] >= 0 else m
            self.cache = w
        return self.cache

    def rotation(self, name):
        return self.world()[self.ids[name]][:3, :3]

    def posed(self, name):
        m = self.world()[self.ids[name]]
        return m[:3, :3] @ self.at(name) + m[:3, 3]

    def aim(self, name, goal):
        """Give a joint the rotation goal in armature space, whatever its parent does."""
        p = self.parent[self.ids[name]]
        above = self.world()[p][:3, :3] if p >= 0 else np.eye(3)
        self.set(name, above.T @ goal)

    def skin(self, points, ids, weights):
        """Pose points with rows of joint ids and weights."""
        w = self.world()[ids]
        out = np.einsum('nkij,nj->nki', w[:, :, :3, :3], points) + w[:, :, :3, 3]
        return np.einsum('nki,nk->ni', out, weights)

    def write(self, arm):
        """Store the pose on a Blender armature."""
        from mathutils import Matrix
        self.world()                    # brings the followers up to date
        for i, name in enumerate(self.names):
            joint = arm.pose.bones[name]
            rest = self.rest[i][:3, :3]
            joint.rotation_mode = 'QUATERNION'
            joint.rotation_quaternion = Matrix((rest.T @ self.turns[i] @ rest).tolist()).to_quaternion()
            joint.location = (rest.T @ self.moves[i]).tolist()
            joint.scale = (1., 1., 1.)

    def read(self, arm):
        """Take over the pose of a Blender armature."""
        for i, name in enumerate(self.names):
            joint = arm.pose.bones[name]
            rest = self.rest[i][:3, :3]
            basis = np.array(joint.matrix_basis)
            self.turns[i] = rest @ basis[:3, :3] @ rest.T
            self.moves[i] = rest @ basis[:3, 3]
        self.cache = None
        return self


def limb(start, goal, upper, lower, hint):
    """Middle joint of a two-part limb. The hint is the direction the joint points to."""
    d = goal - start
    length = np.linalg.norm(d)
    reach = np.clip(length, abs(upper - lower) + 1e-4, (upper + lower) * .9995)
    axis = unit(d)
    side = np.asarray(hint, dtype='d') - axis * (axis @ np.asarray(hint, dtype='d'))
    side = unit(side)
    c = np.clip((upper ** 2 + reach ** 2 - lower ** 2) / (2. * upper * reach), -1., 1.)
    a = acos(c)
    return start + upper * (cos(a) * axis + sin(a) * side), start + axis * reach


def leg(rig, tail, place, out, knee=0.):
    """Plant one flat sole. place moves the ankle over the ground, out turns the toes.

    Returns how far the leg is from reaching the ground, in metres.
    """
    s = SIDES[tail]
    hip, joint, ankle = (rig.at(k + '_' + tail) for k in ('thigh', 'calf', 'foot'))
    toe = rig.at('ball_' + tail) - ankle
    bound = degrees(atan2(s * toe[0], -toe[1]))
    foot = turn((0., 0., 1.), s * (out - bound))
    goal = ankle + [place[0], place[1], 0.]
    start = rig.posed('thigh_' + tail)
    a, b = np.linalg.norm(joint - hip), np.linalg.norm(ankle - joint)
    ahead = radians(out + knee)
    middle, end = limb(start, goal, a, b, (s * sin(ahead), -cos(ahead), 0.))
    above = rig.rotation('pelvis')
    r = between(above @ (joint - hip), middle - start) @ above
    # Let the knee roll with the foot by the share a hip allows.
    r = turn(middle - start, s * .55 * (out - bound)) @ r
    rig.aim('thigh_' + tail, r)
    rig.aim('calf_' + tail, between(r @ (ankle - joint), end - middle) @ r)
    rig.aim('foot_' + tail, foot)
    rig.aim('ball_' + tail, foot)
    return float(np.linalg.norm(goal - end))


class Hand:
    """Axes of one hand in the bind pose. along: to the fingers. side: to the thumb. palm: out of it."""

    def __init__(self, rig, tail):
        self.rig, self.tail, self.sign = rig, tail, SIDES[tail]
        at = lambda k: rig.at(f'{k}_{tail}')
        self.wrist = at('hand').copy()
        self.along = unit(at('middle_01') - self.wrist)
        row = at('index_01') - at('pinky_01')
        self.side = unit(row - self.along * (row @ self.along))
        self.palm = self.sign * np.cross(self.along, self.side)
        self.length = float(np.linalg.norm(at('middle_01') - self.wrist))
        self.width = float(np.linalg.norm(row))
        self.axes = np.stack((self.along, self.side, self.palm), axis=1)
        self.joints = {}
        for digit in DIGITS:
            chain = [f'{digit}_0{n}_{tail}' for n in (1, 2, 3)]
            pts = [rig.at(k) for k in chain]
            tip = pts[2] + (pts[2] - pts[1]) * (.95 if digit == 'thumb' else .86)
            self.joints[digit] = chain, np.array(pts + [tip])

    def point(self, along, side, palm):
        """A bind-space point from hand coordinates, in units of the palm's length."""
        return self.wrist + self.axes @ (np.array((along, side, palm)) * self.length)

    def direction(self, along, side, palm):
        return unit(self.axes @ np.array((along, side, palm), dtype='d'))

    def flex_axis(self, digit):
        """Turning about this by a positive angle closes the finger."""
        _, pts = self.joints[digit]
        way = unit(pts[3] - pts[0])
        if digit == 'thumb':
            # The nail of these thumbs faces the thumb side, so the pad closes across the palm.
            return unit(np.cross(way, -self.side + .15 * self.palm))
        return unit(np.cross(way, self.palm))


def arm(rig, tail, goal, wrist, elbow, share=.5):
    """Bring a hand to a rotation and a wrist position. Returns angles to judge the joints by."""
    s = SIDES[tail]
    sh, el, wr = (rig.at(k + '_' + tail) for k in ('upperarm', 'lowerarm', 'hand'))
    start = rig.posed('upperarm_' + tail)
    a, b = np.linalg.norm(el - sh), np.linalg.norm(wr - el)
    middle, end = limb(start, np.asarray(wrist, dtype='d'), a, b, elbow)
    above = rig.rotation('clavicle_' + tail)
    upper = between(above @ (el - sh), middle - start) @ above
    rig.aim('upperarm_' + tail, upper)
    lower = between(upper @ (wr - el), end - middle) @ upper
    way = unit(end - middle)
    # The forearm turns the hand. Its cloth follows by half and the helper joints by the rest.
    roll, swing = split_twist(goal @ lower.T, way)
    rig.aim('lowerarm_' + tail, turn(way, share * roll) @ lower)
    axis = unit(wr - el)
    for name, part in (('lowerarm_twist_01_', .33), ('lowerarm_twist_02_', .72)):
        rig.set(name + tail, turn(axis, (part - share) * roll))
    rig.aim('hand_' + tail, goal)
    hand = Hand(rig, tail)
    local = lower @ hand.axes
    bent = (turn(way, roll) @ local).T @ (goal @ hand.along)
    return {'reach_mm': round(1000. * float(np.linalg.norm(end - wrist)), 1),
            'elbow_bend': round(degrees(acos(np.clip(unit(middle - start) @ way, -1., 1.))), 1),
            'forearm_roll': round(roll, 1),
            'wrist_flex': round(degrees(atan2(bent[2], bent[0])), 1),
            'wrist_side': round(degrees(atan2(bent[1], bent[0])), 1),
            'elbow': [round(float(k), 3) for k in middle]}
