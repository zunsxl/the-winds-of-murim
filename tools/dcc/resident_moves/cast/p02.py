"""02 · Lighter pilot"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, Reach
from cast.p01 import DOWN, UP, aside, detour, seated
from keys import Clip, Track, ease

KNEE = {t: replace(m.ON_KNEE, at=(.01, .155, .24)) for t in 'lr'}
S = dict(squat=(0.78, 0.14, 49.0, 14.0, 0.6, 0.15), free='r', doze=True, hang={t: replace(m.HANG, at=(.47, .16, -1.)) for t in 'lr'}, lap=KNEE, bare_lap=KNEE)


def over(share, *names):
    return [seated(n, share, knot='aux_madder_knot_1', turns=(42., 12.)) for n in names]


def nodding(make, wakes=False):
    """Sitting down on the bed ends with the head sunk as in Sleep, and getting up begins so."""
    def made(b, S):
        c, asleep = make(b, S), m.Sleep(b, S).pose(0.)
        inner = c.pose

        def pose(t):
            out, s = inner(t), ease(((1. - t if wakes else t) - .72) / .28)
            out.back, out.head = (tuple((1. - s) * np.array(a) + s * np.array(z)) for a, z in ((out.back, asleep.back), (out.head, asleep.head)))
            return out
        return replace(c, pose=pose)
    return made


SitDown, SitDownBare, LieDown = over(DOWN, 'SitDown', 'SitDownBare', 'LieDown')
StandUp, StandUpBare, GetUp = over(UP, 'StandUp', 'StandUpBare', 'GetUp')
Sit, SitBare, Eat, Sleep = over(lambda t: 1., 'Sit', 'SitBare', 'Eat', 'Sleep')
LieDown, GetUp = nodding(LieDown), nodding(GetUp, True)


def PickUp(b, S):
    """She squats deep with a straight back, for in a bend one looks into the hollow cape. The hands go down outside the raised knees. The bundle
    swings a little ahead while the forearms come round behind it.
    """
    round_knees = [(.10, .20, .25, .33, (.13, .06, .04))]
    return aside(detour(b, m.PickUp(b, S), l=round_knees, r=round_knees), 'ik_hand_gun', (0., .04, 0.), .66, .76, .84, .97)


def Work(b, S):
    """Runs a hand down the mooring line for worn strands, tugs at it, then looks out over the water. She rides the quay like a deck."""
    line = lambda up, ahead=.50: Reach(at=(-.27, ahead, up), fingers=(-.90, .20, .38), palm=(.10, -1., .05), elbow=(.8, .1, -.9), grip='hooked')
    k = Track(1.)
    k.at(0., hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., -2.), hands_r=HOLD)
    k.at(.20, back=(4., 0., 5.), head=(9., 0., 8.), hands_r=line(-.12))
    k.at(.42, hips=(.014, 0., -.004), tilt=(0., 1.2, 0.), back=(6., 0., 6.), head=(14., 0., 8.), hands_r=line(-.42, .52))
    k.at(.50, hands_r=line(-.38, .60), back=(3., 0., 3.)).at(.57, hands_r=line(-.42, .52), back=(6., 0., 6.), head=(13., 0., 8.))
    k.at(.76, hands_r=HOLD, back=(0., 0., 0.), head=(-3., 0., -10.), hips=(-.012, 0., -.002), tilt=(0., -1., 0.)).at(.86, head=(-3., 0., -10.))
    return Clip('Work', 168, k.pose, loop=True)
