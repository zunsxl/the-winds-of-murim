"""18 · Weaver"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, Reach
from cast.p13 import PALM, Eat, PickUp, Sweep, clinging, folded  # noqa: F401  the same skirt, the same short arms
from keys import Clip, Track

S = dict(squat=(0.61, 0.05, 44.35, 60.87, 0.58, 0.13), free='l', seat_ahead=.05, bare_lap=PALM)


def Work(b, S):
    """Feeling a new thread for knots: she lifts it to the light, the left fingers run along it to the shuttle and back, and she lets it down again."""
    k = Track(1.)
    along = lambda run, up: Reach(shift=(-run, .05 * run, up))
    k.at(0., hands_l=HOLD, hands_r=HOLD, head=(0., 0., 0.), back=(0., 0., 0.), hips=(0., 0., 0.), tilt=(0., 0., 0.))
    k.at(.18, hands_l=along(0., .12), hands_r=along(0., .12), head=(4., 0., -4.), back=(-2., 0., 4.), hips=(.010, 0., -.002), tilt=(0., .6, 0.))
    k.at(.40, hands_l=along(.05, .12), head=(7., 3., -7.)).at(.48, hands_l=along(.038, .12)).at(.54, hands_l=along(.05, .12), head=(8., 3., -7.))
    k.at(.74, hands_l=along(0., .12), hands_r=along(0., .12), head=(5., -2., -2.), back=(-2., 0., 4.), hips=(-.008, 0., -.002), tilt=(0., -.5, 0.))
    return Clip('Work', 165, k.pose, loop=True)


def TakeOff(b, S):
    """The hand with the shuttle goes down 16 cm further out, clear of the skirt."""
    clip = folded(b, m.TakeOff(b, S), (.0, .34), (.60, .92))
    inner = clip.pose

    def pose(t):
        out, far = inner(t), .16 * np.sin(np.pi * np.clip((t - .06) / .40, 0., 1.)) ** 2
        rows = [(1., out.hands['r'])] if isinstance(out.hands['r'], Reach) else out.hands['r']
        out.hands['r'] = [(k, _aside(r, far)) for k, r in rows]
        return out
    return replace(clip, pose=pose)


def _aside(reach, far):
    """The goal of the right hand, moved outwards."""
    if reach.fixed is not None:
        return replace(reach, fixed=tuple(np.subtract(reach.fixed, (0., 0., 0., far) + (0.,) * 12)))
    return reach if reach.at else replace(reach, shift=(reach.shift[0] + far, *reach.shift[1:]))


globals().update({n: (lambda n: lambda b, S: clinging(S, getattr(m, n)(b, S)))(n) for n in ('StumbleF', 'StumbleB', 'StumbleL', 'StumbleR')})
