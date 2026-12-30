"""10 · Customs scribe"""
from dataclasses import replace

import moves as m
from body import Reach
from cast.p07 import bowing, remade
from keys import Clip, Track

SIDE = replace(m.HANG, at=(.49, .13, -1.))
S = dict(squat=(0.64, 0.02, 57.61, 57.71, 0.0, 0.1), free='r', free_grip='own', hang={'l': SIDE, 'r': SIDE}, rest_at=(.20, .34),
         bare_lap={t: replace(m.ON_KNEE, at=(-.02, .145, .22)) for t in 'lr'})
# The elbows out on the knees, or the forearms flip when the hands come up from the tools.
TakeOff = bowing(remade(m.TakeOff, lambda t, r: replace(r, elbow=(.9, .2, .5)), 'knee'), 14., 10.)

# The shaft stays farther from the pleats, which stand out below.
Sweep = remade(m.Sweep, lambda t, r: replace(r, at=(r.at[0], r.at[1] + (.14 if t == 'l' else .08), r.at[2] + (.08 if t == 'l' else 0.))))


def Work(b, S):
    """Writes a column of three short strokes, holds the tally off to check it, then counts the goods before the desk."""
    def stroke(down, off=0.):
        """The brush on the tally, `down` metres along the column and `off` metres above the slip."""
        return Reach(shift=(0., -.91 * down - .42 * off, -.42 * down + .91 * off))
    held = {'hands_l': Reach(shift=(0., -.02, .03), spin=(-6., 0., 0.)), 'hands_r': Reach(shift=(.08, -.05, .0), spin=(0., 0., 12.))}
    k = Track(1.)
    k.at(0., hands_l=m.keep(S, 'l'), hands_r=m.keep(S, 'r'), back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.))
    for t, down in ((.04, 0.), (.16, .03), (.28, .06)):
        k.at(t, hands_r=stroke(down)).at(t + .06, hands_r=stroke(down + .022)).at(t + .09, hands_r=stroke(down + .025, .010))
    k.at(.38, hands_l=m.keep(S, 'l'), head=(4., 0., -1.), back=(3., 0., 0.), hips=(-.010, 0., -.001))
    k.at(.50, **held, head=(3., 3., 0.), back=(0., 0., 0.), hips=(.008, 0., 0.)).at(.58, head=(3., 3., 0.))
    k.at(.70, head=(-9., 0., 14.), back=(-1., 0., 0.)).at(.80, **held, head=(-8., 0., 4.), back=(-1., 0., 0.), hips=(.006, 0., 0.))
    return Clip('Work', 168, k.pose, loop=True)
