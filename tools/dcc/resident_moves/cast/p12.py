"""12 · Guild broker"""
from dataclasses import replace

import moves as m
from body import HOLD, Reach
from cast.p07 import curved, drawn_out, eating, remade, slower, swapped
from cast.p09 import level
from keys import Clip, Track

SIDE = replace(m.HANG, at=(.52, .10, -.99))
S = dict(squat=(0.47, 0.09, 66.0, 51.22, 0.0, 0.15), free='r', lap={'l': HOLD, 'r': HOLD}, hang={'l': SIDE, 'r': SIDE}, seat_ahead=.07, rest_at=(.30, .42),
         bare_lap={'l': replace(m.ON_KNEE, at=(.02, .15, .20)), 'r': replace(m.ON_KNEE, at=(.02, .18, .20))})

# The counting frame goes round the robe, which stands out in front of a crouch. The idle arm hangs beside it.
IDLE = Reach(at=(.36, .26, .34), fingers=(-.05, .25, -1.), palm=(-1., -.1, 0.), elbow=(.7, -1., .3), space='floor', grip='easy')
round_robe = curved(swapped(m.TakeOff, lambda t, r: IDLE if t == 'r' and r is m.ON_KNEE else r), ('l', .08, .44, (.06, .14, .03)), ('r', .06, .42, (.08, .05, 0.)))


def TakeOff(b, S):
    """The tag at the belt goes with the right thigh. Upright a little, in the crouch enough to lie on the robe and not in it."""
    c, (thigh, share) = drawn_out(round_robe(b, S), 'l'), b.rig.follow['aux_gear_a_01']

    def pose(t):
        out = c.pose(t)
        b.rig.follow['aux_gear_a_01'] = thigh, share + (.30 - share) * float(m.ease(-out.hips[2] / (.35 * b.leg)))
        return out
    return replace(c, pose=pose)


# The long sleeves hang from the wrists, so both hands stay up while the lap rises towards them.
SitDown, Sit, StandUp, Salute = (level(k) for k in (slower(m.SitDown, 66), m.Sit, slower(m.StandUp, 64), m.Salute))           # old
SitDownBare, StandUpBare = slower(m.SitDownBare, 66), slower(m.StandUpBare, 64)
Eat = eating((1., -.1, -.5), bowl=(.06, .12, .22))
# The broom stands off the wide hem, and the hands high enough for the sleeves to clear it.
Sweep = remade(m.Sweep, lambda t, r: replace(r, at=(r.at[0] + (.07 if t == 'l' else .06), r.at[1] + (.14 if t == 'l' else .08), r.at[2] + (.14 if t == 'l' else .04))))


def Work(b, S):
    """Reckons: the finger flicks one bead after another along the frame, then a look up at the customer with the sum."""
    k = Track(1.)
    k.at(0., hands_l=m.keep(S, 'l'), hands_r=m.keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.))
    for t, along, up in ((.04, 0., 0.), (.13, .020, .006), (.22, -.012, 0.), (.31, .014, .006), (.42, -.020, .003)):
        k.at(t, hands_r=Reach(shift=(-along, 0., up + .012), spin=(-5., 0., 0.)))
        k.at(t + .035, hands_r=Reach(shift=(-along, .010, up), spin=(5., 0., 0.)))
    k.at(.30, back=(2., 0., 0.), head=(4., 0., -2.), hips=(-.008, 0., -.001))
    k.at(.58, hands_r=Reach(shift=(.05, -.03, .05), spin=(-14., 0., 0.)), hands_l=Reach(shift=(0., .02, .01), spin=(5., 0., 0.)))
    k.at(.66, back=(-1., 0., 3.), head=(-10., 3., 4.), hips=(.010, 0., -.001))
    k.at(.82, back=(1., 0., 3.), head=(-7., 3., 4.), hips=(.010, 0., -.001), hands_r=Reach(shift=(.05, -.03, .05), spin=(-14., 0., 0.)),
         hands_l=Reach(shift=(0., .02, .01), spin=(5., 0., 0.)))
    return Clip('Work', 180, k.pose, loop=True)


def LieDown(b, S): return m.swept(b, S, m.LieDown(b, S))        # noqa: E704
