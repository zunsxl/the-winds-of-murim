"""14 · Lantern maker"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, Reach
from cast.p13 import level
from keys import Clip, Track, ease

# The brush lies across the thigh, bristles beyond the hand.
BRUSH = Reach(at=(.0, .13, .16), fingers=(-.90, -.05, -.45), palm=(0., -1., 0.), elbow=(.75, -.45, .5), space='knee', grip='own')
S = dict(squat=(0.4, 0.11, 49.81, 57.31, 0.2, 0.13), free='r', free_grip='own', lap={'r': BRUSH}, seat_apart=.15, seat_ahead=.10, rest={'l': 'upright', 'r': 'lying'})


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


TASSEL = .106                                                             # metres that it hangs below the base of the lantern


def TakeOff(b, S):
    """The lantern is set on its base. The tassel is stiff and goes into the ground, or the lantern would stand on it."""
    clip = m.TakeOff(b, S)
    pose, things, down = clip.pose, clip.things, .46

    def lower(t):
        out, sunk = pose(t), TASSEL * ease((t - .30) / (down - .02 - .30))
        rows = [(1., out.hands['l'])] if isinstance(out.hands['l'], Reach) else out.hands['l']
        out.hands['l'] = [(k, r if r.fixed is None else replace(r, fixed=(*r.fixed[:11], r.fixed[11] - sunk, *r.fixed[12:]))) for k, r in rows]
        return out

    def stands(b, t):
        out = things(b, t)
        if t >= down and 'ik_hand_l' in out:
            out['ik_hand_l'] = m.raised(out['ik_hand_l'], -TASSEL)
        return out
    return replace(clip, pose=lower, things=stands)


def _hung(name, down=0.):
    """The lantern hangs plumb. down(t): metres that the arm comes down from eye level."""
    def make(b, S):
        return level(b, getattr(m, name)(b, S), 'l', move=lambda t: (0., 0., -down(t) if callable(down) else -down))
    return make


def _face_free(name, soon=.24, late=.76):
    """The delivered arm holds the lantern before his eyes. While he greets or is jostled it comes down to the belt, the elbow under the hand."""
    def make(b, S):
        low = lambda t: ease(t / soon) * (1. - ease((t - late) / (1. - late)))
        clip = level(b, getattr(m, name)(b, S), 'l', move=lambda t: (.07 * low(t), .12 * low(t), -.36 * low(t)))
        inner, own = clip.pose, b.elbow['l'] * (1., -1., 1.)

        def pose(t):
            out, w = inner(t), low(t)
            out.hands['l'] = [(k, replace(r, elbow=tuple((1. - w) * own + w * np.array((.55, -.35, -1.))))) for k, r in out.hands['l']]
            return out
        return replace(clip, pose=pose)
    return make


SEATED = .14
globals().update({n: _hung(n, .22) for n in ('Frail', 'Snow')}, Sit=_hung('Sit', SEATED),
                 SitDown=_hung('SitDown', lambda t: SEATED * ease(t / .7)), StandUp=_hung('StandUp', lambda t: SEATED * (1. - ease((t - .3) / .7))),
                 **{n: _face_free(n) for n in ('Salute', 'GestureOut', 'StumbleF', 'StumbleB', 'StumbleL', 'StumbleR')},
                 **{n: _hung(n) for n in ('DoorPush', 'DoorPull', 'DoorSlide')})
