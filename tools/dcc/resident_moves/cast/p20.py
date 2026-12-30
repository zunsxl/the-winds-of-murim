"""20 · Water carrier"""
from dataclasses import replace

import numpy as np

import moves as m
from cast.p19 import Sweep, late  # noqa: F401  Sweep as wide as his, clear of the trousers
from body import HOLD, Reach
from keys import Clip, Track

# Seated, the ladle points ahead over the knee and not down through both thighs.
KNEE = {t: replace(m.ON_KNEE, at=(0., .155, .18)) for t in 'lr'}               # on top of the wide trousers
HANG = {'l': replace(m.HANG, at=(.54, .16, -1.02)), 'r': replace(m.HANG, at=(.46, .16, -1.02))}
S = dict(squat=(0.29, 0.11, 66.0, 70.81, 0.0, 0.11), free='r', bare_lap=KNEE, hang=HANG, lap={'l': Reach(shift=(.03, .21, .20), spin=(-42., 0., 0.), elbow=(.8, -.8, -.2))})


def Eat(b, S):
    """The left elbow stands off, clear of the vest."""
    c = m.Eat(b, S)
    pose = c.pose

    def clear(t):
        out = pose(t)
        out.hands['l'] = [(k, replace(r, at=(r.at[0] + .06, r.at[1] + .08, r.at[2]), elbow=(1., .1, -.7))) for k, r in out.hands['l']]
        return out
    return replace(c, pose=clear)


def TakeOff(b, S):
    """While the right hand lowers the barrel, the ladle comes forward over the knee."""
    c = m.TakeOff(b, S)
    c = late(c, 'l', c.aside[0] / .24)
    pose, a = c.pose, c.aside[0] / .24

    def forward(t):
        out = pose(t)
        if t < a:
            u = float(np.clip(-out.hips[2] / .25, 0., 1.))
            out.hands['l'] = [(1. - u, HOLD), (u, S['lap']['l'])]
        return out
    return replace(c, pose=forward)


def Work(b, S):
    """Hitches the barrel up his back, then pours a ladle of water out in front of the door and shakes off the drops."""
    k = Track(1.)
    still = dict(tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(0., hips=(0., 0., 0.), **still, hands_l=HOLD)
    k.at(.08, hips=(0., 0., -.05), tilt=(3., 0., 0.), back=(7., 0., 0.), head=(-3., 0., 0.))
    k.at(.15, hips=(0., .012, .0), tilt=(-1., 0., 0.), back=(1., 0., -2.), head=(0., 0., 0.))
    k.at(.24, hips=(.01, 0., -.002), **still, hands_l=HOLD)
    full, pour = Reach(shift=(-.06, .17, .20), spin=(-32., 0., -8.), elbow=(.7, -.7, -.6)), Reach(shift=(-.10, .24, .17), spin=(-14., -64., -8.), elbow=(1., -.3, -.3))
    k.at(.44, hips=(.018, .01, -.006), tilt=(1., 1., 0.), back=(5., 0., -5.), head=(9., 0., 3.), hands_l=full)
    k.at(.56, hands_l=pour).at(.66, hands_l=pour, hips=(.018, .01, -.008), tilt=(1., 1., 0.), back=(7., 0., -6.), head=(12., 0., 3.))
    k.at(.71, hands_l=Reach(shift=(-.10, .24, .13), spin=(-2., -67., -8.), elbow=(1., -.3, -.3))).at(.75, hands_l=pour)
    k.at(.80, back=(4., 0., -3.), head=(4., 0., 6.))
    return Clip('Work', 162, k.pose, loop=True)
