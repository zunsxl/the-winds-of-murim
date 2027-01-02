"""06 · Fish seller"""
from dataclasses import replace

import numpy as np

import moves as m
from body import Reach
from cast.p01 import detour
from cast.p02 import nodding
from cast.p03 import stout
from cast.p07 import drawn_out
from keys import Clip, Track, ease

KNEE = {t: replace(m.ON_KNEE, at=(.03, .14, .18)) for t in 'lr'}
S = dict(squat=(0.54, 0.03, 51.46, 72.0, 0.7, 0.11), free='r', doze=True, hang={t: replace(m.HANG, at=(.50, .20, -1.)) for t in 'lr'}, bare_lap=KNEE)
LieDown, GetUp = nodding(m.LieDown), nodding(m.GetUp, True)


def astride(make):
    """He squats with the knees far apart, so that the arms pass between trousers this wide."""
    def made(b, S):
        c = make(b, S)
        inner = c.pose

        def pose(t):
            out = inner(t)
            s = ease((-out.hips[2] / b.leg - .10) / .25)
            for t_, knee in out.knees.items():
                if knee is not None:
                    out.knees[t_] = (1. - s) * knee[0] + 1.5 * s, knee[1], knee[2]
            return out
        return replace(c, pose=pose)
    return made


Sweep, PickUp = stout(.13, 'Sweep', 'PickUp')
Eat, = stout(.24, 'Eat')          # folded any tighter the forearm would come through its sleeve
PickUp = astride(PickUp)


def TakeOff(b, S):
    """Both hands keep clear of the belly, and the right one takes the basket by its rope."""
    return detour(b, drawn_out(m.TakeOff(b, S), 'l', 80), l=[(.49, .60, .66, .735, (.10, .12, .08)), (.80, .86, .93, .995, (.10, 0., 0.))],
                  r=[(.037, .10, .13, .185, (.14, .08, -.04)), (.135, .185, .21, .29, (.14, .03, 0.)), (.21, .305, .33, .445, (.12, 0., -.06))])


def Work(b, S):
    """Flicks the flies off the catch with his cloth, three lazy strokes, then straightens up and nods at a customer."""
    k = Track(1.)
    low = dict(hips=(.012, .01, -.012), tilt=(3., 0., 0.), back=(9., 0., 4.), head=(7., 0., 5.))
    k.at(0., hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., -4.)).at(.18, **low).at(.60, **low)
    k.at(.78, hips=(-.010, 0., -.002), tilt=(0., 0., 0.), back=(-2., 0., -2.), head=(-4., 0., -8.)).at(.86, head=(6., 0., -8.))

    def pose(t):
        out, turn_ = k.pose(t), 2. * np.pi * 7.5 * (t - .2)
        much, stroke = ease((t - .08) / .12) * (1. - ease((t - .58) / .12)), np.sin(turn_)
        out.hands['l'] = Reach(shift=((.10 + .095 * stroke) * much, .13 * much, (.05 + .025 * np.cos(turn_)) * much), spin=(6. * much, -10. * much * stroke, 10. * much * stroke))
        return out
    return Clip('Work', 162, pose, loop=True)
