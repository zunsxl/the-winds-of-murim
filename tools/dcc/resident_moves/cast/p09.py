"""09 · Scales inspector

Beam, weight and pan are one stiff piece between both hands. It hangs level whatever the back does, or the pan would swing through the coat."""
from dataclasses import replace

import numpy as np
from scipy.spatial import ConvexHull

import moves as m
from body import HOLD, Reach
from cast import p11
from cast.p07 import both, by_the_loop, curved, eating, swapped
from keys import Clip, Track
from pose_rig import SIDES, between

SIDE = replace(m.HANG, at=(.50, .13, -.99))
S = dict(squat=(0.43, 0.17, 58.04, 72.0, 0.54, 0.16), free='l', hang={'l': SIDE, 'r': SIDE})


def level(make, lift=.38):
    """A shared move with the scale kept level. It sinks less than the body, by the share `lift`, so that the pan stays over the knees."""
    def Move(b, S):
        c = make(b, S)

        def pose(t):
            out = c.pose(t)
            b.solve(replace(out, hands={t: HOLD for t in 'lr'}))
            middle = .5 * (b.at['hand_l'] + b.at['hand_r'])
            joint = b.rig.ids['spine_05']
            w = b.rig.world()[joint] @ b.unmove[joint]
            go = w[:3, :3] @ middle + w[:3, 3] - middle
            hang = {t: Reach(space='floor', shift=(s * go[0], -go[1], (1. - lift) * go[2])) for t, s in SIDES.items()}
            for t in 'lr':
                rows = [(1., out.hands[t])] if isinstance(out.hands[t], Reach) else out.hands[t]
                out.hands[t] = [(w, hang[t] if r is HOLD else r) for w, r in rows]
            return out
        return replace(c, pose=pose)
    return Move


SitDown, Sit, StandUp, Loaded, Frail, Snow, Salute = (level(k) for k in (m.SitDown, m.Sit, m.StandUp, m.Loaded, m.Frail, m.Snow, m.Salute))
DoorPush, DoorPull, DoorSlide, GestureOut = (level(k) for k in (p11.DoorPush, m.DoorPull, p11.DoorSlide, m.GestureOut))
StumbleF, StumbleB, StumbleL, StumbleR = (level(k) for k in (m.StumbleF, m.StumbleB, m.StumbleL, m.StumbleR))

Eat = eating((1., .1, -.7), bowl=(.06, .10, .02))


def rows_of(hand):
    return [(1., hand)] if isinstance(hand, Reach) else hand


def TakeOff(b, S):
    """The scale is one stiff piece. It is laid on its side, beam on the ground and pan on the rim, instead of balancing on the pan."""
    c = by_the_loop(b, level(m.TakeOff)(b, S))
    points, joint = m.own_points(b, 'Right')[0], 'ik_hand_r'
    c.solve(b, c.frames)
    old = b.world()[b.rig.ids[joint]]
    sides = ConvexHull(points).equations[:, :3]
    down = min(sides, key=lambda d: (points @ d).max() - (points @ d).mean())          # where it lies lowest
    r = between(old[:3, :3] @ down, -m.Z) @ old[:3, :3]
    grip = b.hand['r'].wrist + b.palm['r']
    new = m.on_floor(points, r, (0., 0.))
    new[:2, 3] += (old[:3, :3] @ grip + old[:3, 3] - new[:3, :3] @ grip - new[:3, 3])[:2]         # under the hand that lets go
    skin, hand = b.person.parts['Body'], b.rig.ids['hand_r']
    mine = (skin.ids == hand).argmax(axis=1), (skin.ids == hand).any(axis=1)
    held = skin.v[mine[1] & (skin.w[np.arange(len(skin.v)), mine[0]] > .5)]
    high = max(0., .012 - float((held @ new[2, :3] + new[2, 3]).min()))                           # the hand stays above the ground
    down_at = (80. + .46 * 82.) / c.frames                                                       # when the shared move lets go
    first = min(np.reshape(q.fixed, (4, 4))[2, 3] for t in np.linspace(0., 1., 60) for _, q in rows_of(c.pose(float(t)).hands['r']) if q.fixed is not None)

    def lower(t, reach):
        """The same grip on the scale where it lies now."""
        if t != 'r' or reach.fixed is None:
            return reach
        return replace(reach, fixed=tuple(m.raised(new, high + np.reshape(reach.fixed, (4, 4))[2, 3] - first).ravel()))

    def things(b, t):
        got = c.things(b, t)
        if t >= down_at:
            got[joint] = m.raised(new, max(0., high - .5 * 9.81 * ((t - down_at) * c.frames / 30.) ** 2))
        return got
    laid_ = swapped(lambda b, S: c, lower)(b, S)

    def pose(t):
        out = laid_.pose(t)
        deeper = .12 * float(m.ease((t - .55) / .12) * m.ease((.95 - t) / .15))               # the beam lies lower than the pan's rim held it
        out.hips = *out.hips[:2], out.hips[2] - deeper
        return out
    # In an arc, or the pan would dip into the ground on the way.
    # And up again outside the coat.
    return replace(curved(lambda b, S: replace(laid_, pose=pose), ('r', .52, .727, (.03, 0., .12)), ('r', .76, .97, (.13, .05, .02)))(b, S), things=things)


def Work(b, S):
    """Lifts the scale, waits while the beam swings itself level, reads it along the beam and lowers it with a short nod."""
    swing = lambda t: np.exp(-5. * t) * np.sin(2 * np.pi * 3.2 * t) if t > 0. else 0.
    k = Track(1.)
    k.at(0., back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.))
    k.at(.20, back=(-2., 0., 2.), head=(3., 0., 9.), hips=(-.010, .004, -.001))
    k.at(.42, back=(1., 0., -2.), head=(4., 0., -4.), hips=(-.012, 0., -.001))
    k.at(.60, back=(3., 0., -3.), head=(5., -3., -7.), hips=(.006, -.004, -.002))
    k.at(.70, back=(3., 0., -3.), head=(10., -3., -6.)).at(.76, back=(2., 0., -2.), head=(3., -2., -4.))
    up = Track(1.).at(0., hips=(0., 0., 0.)).at(.18, hips=(0., .02, .085)).at(.74, hips=(0., .02, .085))

    def pose(t):
        out = k.pose(t)
        out.hands = both(b, up.pose(t).hips, (0., 10. * swing(t - .16) * m.ease((.96 - t) / .2), 0.))
        return out
    return Clip('Work', 168, pose, loop=True)


def LieDown(b, S): return m.swept(b, S, m.LieDown(b, S))        # noqa: E704
