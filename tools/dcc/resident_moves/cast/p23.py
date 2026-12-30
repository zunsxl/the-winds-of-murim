"""23 · Signal keeper"""
from dataclasses import replace

import moves as m
from cast.p19 import reaching
from body import HOLD, HOLD_HIPS, Reach
from keys import Clip, Track, ease

KNEE = {'l': replace(m.ON_KNEE, at=(0., .130, .18)), 'r': replace(m.ON_KNEE, at=(0., .155, .20))}          # on top of the wide trousers
S = dict(squat=(0.5, 0.28, 50.94, 65.88, 0.26, 0.09), free='l', bare_lap=KNEE, hang={t: replace(m.HANG, at=(.50, .15, -1.02)) for t in 'lr'})


def Salute(b, S): return reaching(m.Salute(b, S), 'l', 1.35)    # noqa: E704
def GestureOut(b, S): return reaching(m.GestureOut(b, S), 'l')  # noqa: E704
def StumbleF(b, S): return reaching(m.StumbleF(b, S), 'l')      # noqa: E704
def StumbleB(b, S): return reaching(m.StumbleB(b, S), 'l', 1.3)               # noqa: E704
def StumbleL(b, S): return reaching(m.StumbleL(b, S), 'l')      # noqa: E704
def StumbleR(b, S): return reaching(m.StumbleR(b, S), 'l')      # noqa: E704


IDLE = Reach(at=(.46, .52, -.74), fingers=(-.2, .7, -.7), palm=(-.9, 0., -.3), elbow=(.9, -.5, -.4), grip='easy')


def TakeOff(b, S):
    """While the flag goes down the left arm hangs before the knee. Folded back to the thigh it would come through its sleeve."""
    c = m.TakeOff(b, S)
    pose, a = c.pose, c.aside[0] / .24
    down = a + .49 * (1. - a)

    def loose(t):
        out = pose(t)
        if not isinstance(out.hands['l'], Reach):
            out.hands['l'] = [(k, IDLE if r is m.ON_KNEE else r) for k, r in out.hands['l']]
        if t > down and not isinstance(out.hands['r'], Reach):               # the other hand rises in front of the leg
            off = ease((t - down) / (1. - down) / .34 - .1)
            out.hands['r'] = [(k * (1. - off) if r.fixed else k, r) for k, r in out.hands['r']] + [(off * k, IDLE) for k, r in out.hands['r'] if r.fixed]
        return out
    return replace(c, pose=loose)


def Work(b, S):
    """Looks out to sea under his hand, then lifts the flag and lowers it to the side twice for a ship."""
    k = Track(1.)
    k.at(0., hips=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.), hands_l=HOLD_HIPS, hands_r=HOLD)
    brow = Reach(at=(.055, .150, .105), fingers=(-.93, .05, .35), palm=(-.30, .15, -.95), elbow=(1., .25, -.9), space='mouth', grip='open')
    by = Reach(at=(.72, .62, -.30), fingers=(-.55, .75, .30), palm=(-.45, .1, -.85), elbow=(1., -.3, -.6), grip='rest')           # up in a wide curve, or the elbow would fold through the sleeve
    k.at(.065, through=True, hands_l=by).at(.345, through=True, hands_l=by)
    k.at(.14, hands_l=brow, head=(-2., 0., 5.), back=(-1., 0., 3.)).at(.28, hands_l=brow, head=(-2., 0., -9.), back=(-1., 0., -4.))
    k.at(.40, hands_l=HOLD_HIPS)
    high = Reach(shift=(.04, .10, .27), spin=(4., 6., 0.), elbow=(1., .1, -.7))
    wide = Reach(shift=(.17, .06, .13), spin=(6., 58., 0.), elbow=(.6, -.3, -1.))
    k.at(.36, hands_r=HOLD).at(.50, hands_r=high, back=(-3., 0., 0.), head=(-5., 0., 0.), hips=(0., 0., 0.))
    for t in (.60, .80):
        k.at(t, hands_r=wide, back=(0., -3., -5.), head=(0., 0., -6.), hips=(-.015, 0., -.004))
    k.at(.70, hands_r=high, back=(-3., 0., 0.), head=(-5., 0., 0.), hips=(0., 0., 0.))
    return Clip('Work', 180, k.pose, loop=True)
