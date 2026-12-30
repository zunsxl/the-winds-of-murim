"""14 · Lantern maker"""
import numpy as np

import moves as m
from body import HOLD, Reach
from cast.p13 import level
from keys import Clip, Track, ease

# The brush lies across the thigh, bristles beyond the hand.
BRUSH = Reach(at=(.0, .13, .16), fingers=(-.90, -.05, -.45), palm=(0., -1., 0.), elbow=(.75, -.45, .5), space='knee', grip='own')
S = dict(squat=(0.54, 0.04, 44.83, 49.24, 0.14, 0.09), free='r', free_grip='own', lap={'r': BRUSH}, seat_apart=.15, seat_ahead=.10, rest={'l': 'upright', 'r': 'lying'})


def Work(b, S):
    """Two strokes of paste down the lantern's seam, the lantern turned a little for the second. Then he lifts it to his eye and looks whether it holds."""
    k = Track(1.)
    lamp = lambda up, yaw: Reach(shift=(0., 0., up), spin=(0., 0., yaw))
    brush = lambda off, up: Reach(shift=(-.066 + off, .012, up))
    k.at(0., hands_l=HOLD, hands_r=HOLD, head=(0., 0., 0.), hips=(0., 0., 0.))
    k.at(.12, hands_l=lamp(-.10, 0.), hands_r=brush(.05, .07), head=(5., 0., 2.), hips=(.010, 0., -.002))
    for start, yaw in ((.17, 0.), (.45, 12.)):
        k.at(start, hands_l=lamp(-.10, yaw), hands_r=brush(0., .07)).at(start + .13, hands_l=lamp(-.10, yaw), hands_r=brush(0., -.02))
        k.at(start + .20, through=True, hands_r=brush(.05, .03))
    k.at(.60, head=(7., 0., 2.), hips=(.012, 0., -.002))
    k.at(.78, hands_l=lamp(.0, 14.), hands_r=HOLD, head=(-2., 5., 4.), hips=(-.008, 0., -.001)).at(.90, hands_l=lamp(.0, -8.), head=(-2., 4., 0.))
    return Clip('Work', 156, k.pose, loop=True)


def _hung(name, down=0.):
    """The lantern hangs plumb. down(t): metres that the arm comes down from eye level."""
    def make(b, S):
        return level(b, getattr(m, name)(b, S), 'l', move=lambda t: (0., 0., -down(t) if callable(down) else -down))
    return make


SEATED = .14
globals().update({n: _hung(n, .22) for n in ('Frail', 'Snow')}, Sit=_hung('Sit', SEATED),
                 SitDown=_hung('SitDown', lambda t: SEATED * ease(t / .7)), StandUp=_hung('StandUp', lambda t: SEATED * (1. - ease((t - .3) / .7))),
                 **{n: _hung(n, lambda t: .12 * np.sin(np.pi * t) ** 2) for n in ('StumbleF', 'StumbleB', 'StumbleL', 'StumbleR', 'Salute')},
                 **{n: _hung(n) for n in ('DoorPush', 'DoorPull', 'DoorSlide', 'GestureOut')})
