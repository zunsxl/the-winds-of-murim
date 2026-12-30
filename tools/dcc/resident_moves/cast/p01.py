"""01 · Freight porter"""
from dataclasses import replace

import moves as m
from body import HOLD, Reach, X, turn
from keys import Clip, Track, ease

KNEE = {'l': replace(m.ON_KNEE, at=(.02, .185, .12)), 'r': replace(m.ON_KNEE, at=(.02, .185, .14))}      # over trousers this wide
S = dict(squat=(0.15, 0.04, 57.84, 72.0, 0.04, 0.19), free='l', hang={t: replace(m.HANG, at=(.47, .15, -1.)) for t in 'lr'}, lap={'l': KNEE['l']}, bare_lap=KNEE)


def tails(clip, share, knot='aux_rust_knot_1', turns=(38., 14.)):
    """The sash tails hang from the knot by joints of their own: lift them onto the lap. share(t): 0 standing, 1 seated."""
    def after(b, t):
        for k, a in enumerate(turns):
            b.add(f'{knot}_{k + 1:02d}', turn(X, -a * share(t)))
    return replace(clip, after=after)


def seated(name, share, **knot):
    return lambda b, S: tails(getattr(m, name)(b, S), share, **knot)


DOWN, UP = lambda t: ease((t - .2) / .6), lambda t: 1. - ease((t - .2) / .6)
SitDown, SitDownBare = seated('SitDown', DOWN), seated('SitDownBare', DOWN)
StandUp, StandUpBare = seated('StandUp', UP), seated('StandUpBare', UP)
Sit, SitBare, Eat = (seated(n, lambda t: 1.) for n in ('Sit', 'SitBare', 'Eat'))
LieDown, GetUp = seated('LieDown', UP), seated('GetUp', DOWN)          # flat again on somebody who lies


def Work(b, S):
    """The chest has slipped. He takes hold of the second rope, dips in the knees, heaves it higher and settles under it."""
    rope = Reach(at=(.21, .31, -.20), fingers=(-.88, .30, .36), palm=(-.30, -.95, 0.), elbow=(.9, -.1, -.6), grip='hooked')
    k = Track(1.)
    k.at(0., hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.), hands_l=HOLD, shrug_l=(0., 0.), shrug_r=(0., 0.))
    k.at(.20, hips=(-.018, 0., -.006), tilt=(0., -1., 0.), back=(4., -1.5, 2.), head=(4., 0., 4.), hands_l=rope)
    k.at(.36, hips=(-.008, -.02, -.055), tilt=(4., 0., 0.), back=(11., 0., 0.), head=(-3., 0., 0.), hands_l=rope, shrug_l=(-1., 0.), shrug_r=(-1., 0.))
    k.at(.43, through=True, hips=(0., .01, -.004), tilt=(0., 0., 0.), back=(3., 0., 0.), head=(-2., 0., 0.), shrug_l=(5., 1.), shrug_r=(5., 1.))
    k.at(.52, hips=(.004, 0., -.022), tilt=(2., 0., 0.), back=(7., 0., 0.), head=(-4., 0., 0.), hands_l=rope, shrug_l=(1., 0.), shrug_r=(1., 0.))
    k.at(.66, hips=(.012, 0., -.004), tilt=(0., 1., 0.), back=(3., 1.5, -2.), head=(-2., 0., -8.), hands_l=rope)
    k.at(.86, hands_l=HOLD, head=(0., 0., 5.), shrug_l=(0., 0.), shrug_r=(0., 0.))
    return Clip('Work', 150, k.pose, loop=True)
