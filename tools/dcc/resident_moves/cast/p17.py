"""17 · Orchard grower"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, Reach
from keys import Clip, Track, ease

S = dict(squat=(0.55, 0.11, 50.01, 30.84, 0.0, 0.18), free='l', doze=True, seat_ahead=.10, bare_lap={t: replace(m.ON_KNEE, at=(.02, .155, .19)) for t in 'lr'})


def Work(b, S):
    """Judging a persimmon: up under the brim, turned for a bruise, a sniff, and then held out with a nod. The left hand keeps the rope."""
    k = Track(1.)
    fruit = lambda out, ahead, up, yaw=0., lean=0.: Reach(shift=(out, ahead, up), spin=(0., lean, yaw))
    k.at(0., hands_l=HOLD, hands_r=HOLD, head=(0., 0., 0.), back=(0., 0., 0.), hips=(0., 0., 0.))
    k.at(.20, hands_r=fruit(-.10, -.03, .20, 0.), head=(9., 0., -4.), back=(2., 0., 0.), hips=(.008, 0., -.002))
    k.at(.30, hands_r=fruit(-.10, -.03, .20, -24., 8.), head=(10., 4., -5.)).at(.42, hands_r=fruit(-.10, -.03, .20, 20., -8.), head=(10., -3., -3.))
    k.at(.54, hands_r=fruit(-.13, -.02, .27), head=(12., 0., -2.), back=(5., 0., 0.)).at(.62, hands_r=fruit(-.13, -.02, .27), head=(9., 0., -2.), back=(4., 0., 0.))
    k.at(.80, hands_r=fruit(.0, .07, .02), head=(-3., 0., 2.), back=(3., 0., 0.), hips=(-.006, .01, -.002)).at(.87, hands_r=fruit(.0, .07, .02), head=(5., 0., 2.))
    return Clip('Work', 174, k.pose, loop=True)


def nodding(S, clip, sunk):
    """She sleeps where she sits. sunk(t): how far the head and back have gone down to where Sleep holds them."""
    inner = clip.pose

    def pose(t):
        out, w = inner(t), sunk(t)
        for name, low in (('back', (S['seat_back'] + 15., 1.5, 0.)), ('head', (22., 3., 0.))):
            setattr(out, name, tuple((1. - w) * np.array(getattr(out, name)) + w * np.array(low)))
        return out
    return replace(clip, pose=pose, frames=clip.frames + 14)


def LieDown(b, S):
    return nodding(S, m.LieDown(b, S), lambda t: ease((t - .72) / .28))


def GetUp(b, S):
    return nodding(S, m.GetUp(b, S), lambda t: 1. - ease(t / .26))
