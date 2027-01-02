"""07 · Skein dyer

The wet skein is one stiff piece in the right fist, and the left hand holds its other end."""
from dataclasses import replace

import numpy as np

import moves as m
from body import Reach, Y, Z, euler
from keys import Clip, Track
from pose_rig import SIDES

SIDE = replace(m.HANG, at=(.48, .13, -1.))
S = dict(squat=(0.62, 0.12, 45.0, 60.0, 0.5, 0.1), free='l', hang={'l': SIDE, 'r': SIDE}, seat_ahead=.07, step=.44)

# The right fist at the thigh, thumb inwards and down: the skein slants across the skirt and is out of the left hand's way.
LOW = Reach(at=(.52, .42, -.78), fingers=(.36, .35, -.86), palm=(0., -1., -.35), elbow=(.2, -1., -.3))


def both(b, move=(0., 0., 0.), spin=(0., 0., 0.), space='chest'):
    """Both hands of the stance moved as one, with the thing they hold: (left, ahead, up) metres and (pitch, lean, yaw) about its middle."""
    r, at = euler(*spin), {t: b.at['hand_' + t] for t in 'lr'}
    middle, out = .5 * (at['l'] + at['r']), {}
    for t, s in SIDES.items():
        go = middle + r @ (at[t] - middle) - at[t] + (move[0], -move[1], move[2])
        out[t] = Reach(space=space, shift=(s * go[0], -go[1], go[2]), spin=(spin[0], s * spin[1], s * spin[2]))
    return out


def blend(hand, reach, s):
    """A hand's goal, taken over by another one to the share s."""
    rows = [(1., hand)] if isinstance(hand, Reach) else hand
    return [(w * (1. - s), r) for w, r in rows] + [(s, reach)]


def remade(make, change, space='chest'):
    """A shared move whose own hand goals in a space go through change(side, goal). What is held as in the stance or hangs stays."""
    def Move(b, S):
        c = make(b, S)
        still = [m.keep(m.bare(S), t) for t in 'lr']

        def pose(t):
            out = c.pose(t)
            for k, hand in out.hands.items():
                rows = [(1., hand)] if isinstance(hand, Reach) else hand
                out.hands[k] = [(w, change(k, r) if r.at is not None and r.space == space and r not in still else r) for w, r in rows]
            return out
        return replace(c, pose=pose)
    return Move


def swapped(make, new):
    """A shared move with every hand goal replaced by new(side, goal)."""
    def Move(b, S):
        c = make(b, S)

        def pose(t):
            out = c.pose(t)
            for k, hand in out.hands.items():
                out.hands[k] = [(w, new(k, r)) for w, r in ([(1., hand)] if isinstance(hand, Reach) else hand)]
            return out
        return replace(c, pose=pose)
    return Move


def curved(make, *bows):
    """A shared move with a hand led round something, together with what it holds: (side, from, to, (out, ahead, up) metres at the middle)."""
    def Move(b, S):
        c = make(b, S)

        def pose(t):
            out = c.pose(t)
            for k, a, z, shift in bows:
                s = float(m.ease(2. * (t - a) / (z - a)) * m.ease(2. * (z - t) / (z - a)))
                rows = [(1., out.hands[k])] if isinstance(out.hands[k], Reach) else out.hands[k]
                # The same goal added shifted and taken off unshifted moves the hand and turns nothing.
                out.hands[k] = [*rows, (s, Reach(space='floor', shift=shift)), (-s, Reach(space='floor'))]
            return out
        return replace(c, pose=pose)
    return Move


def eating(elbow, bowl):
    """The shared meal with the bowl moved by (left, ahead, up) arm lengths and the elbow under it held out."""
    def change(t, r):
        at = r.at[0] + (bowl[0] if t == 'l' else -bowl[0]), r.at[1] + bowl[1], r.at[2] + bowl[2]
        return replace(r, at=at, elbow=elbow if t == 'l' else r.elbow)
    return remade(m.Eat, change)


def slower(make, frames):
    """A shared move that takes this many frames."""
    return lambda b, S: replace(make(b, S), frames=frames)


def on_knee(make, side):
    """A shared move in which an idle hand rests on its knee while the crouch is deep, or it would point backwards."""
    def Move(b, S):
        c = make(b, S)

        def pose(t):
            out = c.pose(t)
            out.hands[side] = blend(out.hands[side], m.ON_KNEE, float(m.ease(-out.hips[2] / (.55 * b.leg))))
            return out
        return replace(c, pose=pose)
    return Move


def laid(b):
    """The turn that lays the own load flat on the ground, its long side to the front."""
    points = m.own_points(b, 'Load')[0]
    long, _, thin = np.linalg.svd(points - points.mean(axis=0), full_matrices=False)[2]
    ahead, up = np.sign(long[1]) * Y, np.sign(thin[2]) * Z
    return np.outer(ahead, long) + np.outer(up, thin) + np.outer(np.cross(up, ahead), np.cross(thin, long))


def by_the_loop(b, c, side='l', hold=(28., 44., 57., 71.), near=(20., 40., 48., 57.), elbow=(.9, -.6, .1)):
    """The hand takes the load by its highest loop and goes down with it. In frames: hold, when the hand comes onto the loop, has it, lets go
    and is off; near, when the load is drawn to the hand, until it stands.
    """
    points, rest = m.own_points(b, 'Load')[0], c.things(b, .5)['ik_hand_gun']
    loop = points[(points @ rest[2, :3]).argmax()]                  # the top of the sling once it stands
    held, close = (lambda k, r=r: float(m.ease((k - r[0]) / (r[1] - r[0])) * m.ease((r[3] - k) / (r[3] - r[2]))) for r in (hold, near))

    def pose(t):
        out = c.pose(t)
        s = held(t * c.frames)
        if s > 1e-6:
            b.solve(out)
            load = c.things(b, t)['ik_hand_gun']
            out_, back, up = load[:3, :3] @ loop + load[:3, 3] - b.centre
            hand = Reach(at=(SIDES[side] * out_, -back, up), fingers=(.15, 1., -.25), palm=(0., 0., -1.), elbow=elbow, space='floor', grip='rest')
            out.hands[side] = blend(out.hands[side], hand, s)
        return out

    def things(b, t):
        all_ = c.things(b, t)
        load = all_['ik_hand_gun'].copy()
        load[:3, 3] += close(t * c.frames) * (b.palm_at(side) - load[:3, :3] @ loop - load[:3, 3])
        return {**all_, 'ik_hand_gun': load}
    return replace(c, pose=pose, things=things)


def drawn_out(c, side, first=0, by=(.17, 0., -.012), wait=5.):
    """A thing lies on the open palm, so the hand draws out from under it before it drops. first: frames before the tools go down, wait: frames that takes."""
    n, joint = c.frames, 'ik_hand_' + side
    down, pose = first + .46 * (n - first), c.pose

    def out(t):
        now, f = pose(t), t * n
        if f > down:                                        # the hand comes up that much later
            now.hands[side] = pose(max(down, f - wait * float(m.ease((n - f) / (.35 * (n - down))))) / n).hands[side]
        s = float(m.ease((f - down) / wait) * m.ease((n - f) / (.35 * (n - down))))
        rows = [(1., now.hands[side])] if isinstance(now.hands[side], Reach) else now.hands[side]
        now.hands[side] = [*rows, (s, Reach(space='floor', shift=by)), (-s, Reach(space='floor'))] if s > 0. else rows
        return now

    def things(b, t):
        got = c.things(b, t)
        if joint in got and t * n >= down:
            got[joint] = c.things(b, max(down + 1e-6, t * n - wait) / n)[joint]          # just after the hand let go, not just before
        return got
    return replace(c, pose=out, things=things)


def lowered(make, down, up):
    """A shared move of the left hand, during which the right one takes the skein down between `down` and `up`."""
    def Move(b, S):
        c = make(b, S)

        def pose(t):
            out = c.pose(t)
            out.hands['r'] = blend(out.hands['r'], LOW, m.ease(t / down) * m.ease((1. - t) / (1. - up)))
            return out
        return replace(c, pose=pose)
    return Move


DoorPush, DoorPull, DoorSlide = (lowered(k, .28, .74) for k in (m.DoorPush, m.DoorPull, m.DoorSlide))
# Out here no elbow bends the wrong way in the crouch: the left one with its hand on the knee, the right one over the skein.
OUT = replace(m.ON_KNEE, elbow=(1., .2, .3))
_down = swapped(m.TakeOff, lambda t, r: OUT if t == 'l' and r is m.ON_KNEE else replace(r, elbow=(1., 0., .4)) if t == 'r' and r.fixed is not None else r)


def TakeOff(b, S):
    """The dyed skeins go down by their loop, in her hand all the way."""
    return by_the_loop(b, _down(b, S), hold=(34., 46., 57., 71.), near=(41., 49., 51., 58.))


GestureOut = lowered(m.GestureOut, .20, .80)


def Work(b, S):
    """Holds the wet skein up to the light, turns it to look for pale spots, then snaps the water out twice."""
    k = Track(1.)

    def key(t, move, spin, through=False, **body):
        hands = both(b, move, spin)
        k.at(t, through, hands_l=hands['l'], hands_r=hands['r'], **body)
    key(0., (0., 0., 0.), (0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.))
    key(.20, (.01, .02, .20), (-24., 3., 0.), back=(-3., 0., 0.), head=(-7., 2., 0.), hips=(-.012, .004, -.001))
    key(.36, (-.02, .02, .19), (-12., -2., 3.), back=(-3., 0., -3.), head=(-7., -3., -5.), hips=(-.014, .004, -.002))
    key(.50, (.03, .02, .20), (-20., 3., -4.), back=(-3., 0., 3.), head=(-7., 3., 6.), hips=(.012, .004, -.002))
    key(.64, (0., .03, .05), (0., 0., 0.), back=(3., 0., 0.), head=(3., 0., 0.), hips=(.004, 0., -.004))
    key(.695, (0., .06, -.07), (12., 0., 0.), back=(7., 0., 0.), head=(4., 0., 0.), hips=(0., -.004, -.014))
    key(.76, (0., .03, .05), (-6., 0., 0.), back=(3., 0., 0.), head=(3., 0., 0.), hips=(0., 0., -.004))
    key(.815, (0., .06, -.07), (12., 0., 0.), back=(7., 0., 0.), head=(4., 0., 0.), hips=(0., -.004, -.014))
    return Clip('Work', 150, k.pose, loop=True)
