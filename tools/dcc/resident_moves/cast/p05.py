"""05 · Tea factor"""
from dataclasses import replace

import moves as m
from body import HOLD, Reach
from cast.p01 import detour
from cast.p03 import stout
from keys import Clip, Track

KNEE = {t: replace(m.ON_KNEE, at=(0., .175, .28)) for t in 'lr'}
S = dict(squat=(0.45, 0.12, 63.18, 72.0, 0.09, 0.14), free='r', free_grip='own', hang={t: replace(m.HANG, at=(.53, .17, -.98)) for t in 'lr'}, bare_lap=KNEE)
Eat, Sweep, Loaded, PickUp, GestureOut = stout(.12, 'Eat', 'Sweep', 'Loaded', 'PickUp', 'GestureOut')


def TakeOff(b, S):
    """Down and up again the hands pass beside the wide skirt and not through it."""
    up = .48, .54, .62, .92, (.14, .02, -.05)
    return detour(b, m.TakeOff(b, S), l=[(.02, .18, .27, .42, (.18, .04, .04)), up], r=[(.02, .18, .27, .42, (.12, .08, .04)), up])


def Work(b, S):
    """Lifts the lid, brings the caddy to her nose, breathes in the leaf, and closes it again with care."""
    away, above, shut = Reach(shift=(.20, .0, .01), spin=(0., 14., 0.)), Reach(shift=(-.045, 0., .02)), Reach(shift=(-.05, .003, -.036))
    nose = Reach(shift=(-.125, -.095, .165), spin=(12., 0., 28.), elbow=(1., -.3, -.7))
    k = Track(1.)
    k.at(0., back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.), hands_l=HOLD, hands_r=HOLD)
    k.at(.12, hands_r=away, head=(4., 0., 4.)).at(.14, hands_l=HOLD)
    k.at(.32, hands_l=nose, head=(13., 0., 3.), back=(4., 0., 0.), hips=(0., .006, -.002)).at(.40, head=(10., 0., 3.), back=(-2., 0., 0.))
    k.at(.50, hands_l=nose, head=(4., 0., 0.), back=(-1., 0., 0.)).at(.66, hands_l=HOLD, hands_r=away, head=(8., 0., 5.), back=(2., 0., 0.))
    k.at(.78, hands_r=above, head=(11., 0., 6.)).at(.85, hands_r=shut).at(.90, hands_r=shut, head=(10., 0., 6.))
    return Clip('Work', 174, k.pose, loop=True)
