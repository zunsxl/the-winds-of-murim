"""21 · Offering florist"""
from dataclasses import replace

import numpy as np

import moves as m
from cast.p19 import Sweep, late, reaching  # noqa: F401  Sweep as wide as his, clear of the apron
from body import HOLD, HOLD_HIPS, Reach
from keys import Clip, Track, ease

S = dict(squat=(0.59, 0.14, 51.56, 55.53, 0.0, 0.09), free='r', free_grip='own', rest_at=(.28, .27), hang={'l': replace(m.HANG, at=(.55, .16, -1.02), elbow=(.25, -1., 0.)), 'r': replace(m.HANG, at=(.52, .20, -1.02), elbow=(.8, -.8, 0.))})       # beside the skirt


def StumbleB(b, S): return reaching(m.StumbleB(b, S), 'r', 1.3)               # noqa: E704


RISE = .2                                # how far up her elbow points in the squat
ASIDE = .03, .02                         # metres to her left and back
WIDE = replace(m.HANG, at=(.74, .20, -.98), elbow=(.6, -1., 0.))
ABOVE = Reach(at=(.52, .06, .86), fingers=(.2, .7, -.7), palm=(-.4, -.2, -.9), elbow=(1., -.5, .3), space='floor', grip='easy')
OUT = Reach(at=(.54, .14, .44), fingers=(.1, .7, -.7), palm=(-.6, -.2, -.7), elbow=(1., -.5, .3), space='floor', grip='easy')          # beside the spread skirt


def TakeOff(b, S):
    """The left arm sets the basket down beside the hip that carried it."""
    c = m.TakeOff(b, dict(S, free='l'))
    c = late(c, 'r', c.aside[0] / .24)
    shared, carried = c.pose, c.things
    a = c.aside[0] / .24                 # the share in which the load comes off
    down = a + .49 * (1. - a)

    def clear(b, t):
        """The basket stands farther out, clear of the wide skirt."""
        out = carried(b, t)
        out['ik_hand_gun'] = out['ik_hand_gun'].copy()
        out['ik_hand_gun'][:2, 3] += np.array(ASIDE) * ease((t / a - .40) / .22)
        return out
    c.things = clear
    points, ids, w = m.own_points(b, 'Load')
    b.solve(m.standing(b, S))
    grip = np.linalg.inv(m.rigid(points, b.rig.skin(points, ids, w))) @ b.world()[b.rig.ids['hand_l']]

    def ride(t):
        hand = c.things(b, t)['ik_hand_gun'] @ grip
        hand[2, 3] += .17 * ease((t / a - .26) / .34)          # slides up to the rim, for her arm does not reach the foot of the basket
        return Reach(fixed=tuple(hand.ravel()), elbow=(1., -.6, .3))

    there = ride(.7 * a)
    stoop = m.deep(b, {'l': there}, lean=14., yaw=12., side=.06)
    zero = dict(hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k = Track().at(0., **zero).at(.18 * a, **zero).at(.58 * a, **stoop).at(.76 * a, **stoop).at(a, **zero)

    deepest = shared(down).hips[2]

    def pose(t):
        out = shared(t)
        if t < a:
            body = k.pose(t)
            out.hips, out.tilt, out.back, out.head = body.hips, body.tilt, body.back, body.head
            low = body.hips[2] / stoop['hips'][2]
            out.hands['r'] = Reach(shift=(.12 * low, .06 * low, .15 * low), spin=(-35. * low, 0., 0.))       # the peony stays out of the skirt
            out.hands['l'] = HOLD_HIPS
            b.solve(out)
            on, off = ease((t / a - .16) / .10), ease((t / a - .66) / .22)
            home = ease((t / a - .88) / .12)
            out.hands['l'] = [((1. - on), HOLD_HIPS), (on * (1. - off), ride(t) if t < .7 * a else there), (off * (1. - home), WIDE), (off * home, S['hang']['l'])]
            over = 2.4 * off * (1. - off)                       # lifts off the rim before it comes home
            out.hands['l'] = [(k * (1. - over), r) for k, r in out.hands['l']] + [(over, ABOVE)]
        else:
            rows = [(1., out.hands['l'])] if isinstance(out.hands['l'], Reach) else out.hands['l']
            up = 1. - out.hips[2] / deepest                     # rises with her. Bent double, behind the chest means up
            aside = replace(OUT, at=(OUT.at[0], OUT.at[1], OUT.at[2] + .40 * up), elbow=(1., -.6 * up, RISE - (RISE + .3) * up))
            out.hands['l'] = [(k, aside if r is m.ON_KNEE else r) for k, r in rows]
            if t > down and not isinstance(out.hands['r'], Reach):
                off = ease((t - down) / (1. - down) / .34 - .1)
                out.hands['r'] = [(k * (1. - off) if r.fixed else k, r) for k, r in out.hands['r']] + [(off * k, aside) for k, r in out.hands['r'] if r.fixed]
        return out
    c.pose = pose
    return c


def Work(b, S):
    """Breathes in the scent of a peony, then offers it to the pilgrims with a small bow."""
    k = Track(1.)
    k.at(0., hips=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.), hands_r=HOLD)
    smell = Reach(shift=(.0, .0, .045), spin=(-4., 0., 6.), elbow=(.9, -.1, -.9))
    k.at(.18, back=(3., 0., 0.), head=(15., -5., -7.), hands_r=smell).at(.32, back=(1., 0., 0.), head=(11., -4., -4.), hands_r=smell)
    offer = Reach(shift=(-.02, .15, -.02), spin=(14., 0., -8.), elbow=(.7, -.4, -1.))
    k.at(.54, hips=(-.018, .02, -.006), back=(9., 0., -5.), head=(-5., 3., -3.), hands_r=offer)
    k.at(.62, hands_r=Reach(shift=(-.02, .16, .0), spin=(8., 0., -14.), elbow=(.7, -.4, -1.)), back=(11., 0., -6.), head=(-2., 5., -3.))
    k.at(.74, hips=(-.018, .02, -.006), back=(9., 0., -5.), head=(-6., -2., 4.), hands_r=offer)
    return Clip('Work', 168, k.pose, loop=True)


def LieDown(b, S): return m.swept(b, S, m.LieDown(b, S))        # noqa: E704
