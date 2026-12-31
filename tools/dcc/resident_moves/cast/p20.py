"""20 · Water carrier"""
from dataclasses import replace

import numpy as np

import moves as m
from cast.p19 import Sweep, late, round_by  # noqa: F401  Sweep as wide as his, clear of the trousers
from body import HOLD, Reach, turn
from keys import Clip, Track, ease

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


LADLE = 90., .42, .30, (.8, -.7, .2)           # how it lies: turned by degrees, out, ahead, and where his elbow points


def TakeOff(b, S):
    """While the right hand lowers the barrel, the ladle comes forward over the knee."""
    c = m.TakeOff(b, S)
    c = late(c, 'l', c.aside[0] / .24)
    a = c.aside[0] / .24
    down, points = a + .46 * (1. - a), m.own_points(b, 'Left')[0]
    laid = m.on_floor(points, turn(m.Z, LADLE[0]) @ m.flat_turn(points, b.stance[b.rig.ids['hand_l']][:3, :3], 'lying'), b.centre + (LADLE[1], -LADLE[2], 0.))
    lay = Reach(fixed=tuple(laid.ravel()), elbow=LADLE[3])                     # so that his wrist stays straight
    ahead = Reach(at=(.46, .58, -.72), fingers=(-.2, .8, -.6), palm=(-.9, 0., -.3), elbow=(.9, -.4, -.6), grip='easy')
    shared = c.things
    c = round_by(c, 'r', .52, .88, replace(m.HANG, at=(.92, .74, -.60), elbow=(1., -.6, 0.)), .9)
    pose = c.pose
    b.solve(pose(.66 * a))
    rest = c.things(b, .66 * a)['ik_hand_gun']
    load = m.own_points(b, 'Load')[0] @ rest[:3, :3].T + rest[:3, 3]
    way = load[np.linalg.norm(load - b.palm_at('r'), axis=1).argmin()] - b.palm_at('r')
    hand = b.world()[b.rig.ids['hand_r']].copy()
    hand[:3, 3] += way * max(0., 1. - .02 / np.linalg.norm(way))
    grip = np.linalg.inv(rest) @ hand                       # his hand on the rope of the barrel

    round_ = Reach(at=(.62, .92, -.30), fingers=(-.3, .8, -.4), palm=(-.6, -.2, -.7), elbow=(1., -.2, -.4), grip='hooked')

    def forward(t):
        out = pose(t)
        if t < a:
            u = float(np.clip(-out.hips[2] / .25, 0., 1.))
            out.hands['l'] = [(1. - u, HOLD), (u, S['lap']['l'])]
            b.solve(out)
            ride = Reach(fixed=tuple((c.things(b, t)['ik_hand_gun'] @ grip).ravel()), elbow=(1., -.4, .1), grip='hooked')
            rows = [(1., out.hands['r'])] if isinstance(out.hands['r'], Reach) else out.hands['r']
            on = ease((t / a - .32) / .28) if t < .62 * a else 0.             # from the shoulder on the hand goes with the barrel
            bow = 3.4 * on * (1. - on)                                        # and gets there in a curve round his chest
            out.hands['r'] = [(k * (1. - on) * (1. - bow), ride if r.space == 'floor' else replace(r, at=(.02, .50, -.24), elbow=(1., -.1, -.45)) if r.grip == 'hooked' else r)
                              for k, r in rows] + [(on * (1. - bow), ride), (bow, round_)]                # his vest is thick
            if t > .64 * a:                                                   # lets go of the rope slowly
                w = ease((t / a - .64) / .32)
                out.hands['r'] = [(1. - w, ride), (w, S['hang']['r'])]
        else:
            rows = [(1., out.hands['l'])] if isinstance(out.hands['l'], Reach) else out.hands['l']
            off = ease((t - down) / (1. - down) / .34 - .1)
            out.hands['l'] = [(k * (1. - off) if r.fixed else k, lay if r.fixed else r) for k, r in rows] + [(off * k, ahead) for k, r in rows if r.fixed]
        return out

    def things(b, t):
        out = shared(b, t)
        if t >= down:
            out['ik_hand_l'] = laid
        return out
    return replace(c, pose=forward, things=things)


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
