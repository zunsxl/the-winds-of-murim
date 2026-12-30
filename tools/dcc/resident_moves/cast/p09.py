"""09 · Scales inspector

Beam, weight and pan are one stiff piece between both hands. It hangs level whatever the back does, or the pan would swing through the coat."""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, Reach
from cast import p11
from cast.p07 import both, eating, laid
from keys import Clip, Track
from pose_rig import SIDES

SIDE = replace(m.HANG, at=(.50, .13, -.99))
S = dict(squat=(0.43, 0.17, 57.49, 72.0, 0.51, 0.15), free='l', hang={'l': SIDE, 'r': SIDE})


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


@level
def TakeOff(b, S):
    """While the left hand lays the document case down, the right one holds the scale out in front, clear of head and knees."""
    c = m.TakeOff(b, dict(S, rest_load=laid(b)))
    clear = Reach(space='floor', shift=(.12, .09, -.68), elbow=(.9, -.4, -.3))

    def pose(t):
        out = c.pose(t)
        s = float(m.ease(-out.hips[2] / (.35 * b.leg)))
        rows = [(1., out.hands['r'])] if isinstance(out.hands['r'], Reach) else out.hands['r']
        out.hands['r'] = [(w * k, q) for w, r in rows for k, q in (((1. - s, r), (s, clear)) if r is HOLD else ((1., r),))]
        return out
    return replace(c, pose=pose)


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
