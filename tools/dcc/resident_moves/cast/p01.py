"""01 · Freight porter"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, SIDES, Reach, X, turn
from keys import Clip, Track, ease

KNEE = {'l': replace(m.ON_KNEE, at=(.02, .185, .12)), 'r': replace(m.ON_KNEE, at=(.02, .185, .14))}      # over trousers this wide
S = dict(squat=(0.15, 0.04, 57.84, 72.0, 0.04, 0.19), free='l', hang={t: replace(m.HANG, at=(.47, .15, -1.)) for t in 'lr'}, lap={'l': KNEE['l']}, bare_lap=KNEE)



def moved(b, reach, t, by):
    """A goal moved by (out, ahead, up) metres with its turn unchanged."""
    if reach.fixed is not None:
        way = np.reshape(reach.fixed, (4, 4)).copy()
        way[:3, 3] += SIDES[t] * by[0], -by[1], by[2]
        return replace(reach, fixed=tuple(way.ravel()))
    if reach.at is None:
        return replace(reach, shift=tuple(np.add(reach.shift, by)))
    return replace(reach, at=tuple(np.add(reach.at, np.array(by) / (b.arm if reach.space == 'chest' else 1.))))


def detour(b, clip, **ways):
    """A hand leaves its path to pass round clothes. l, r: [(begin, there, leave, end, (out, ahead, up)), ...] in shares of the clip and metres."""
    inner = clip.pose

    def pose(t):
        out = inner(t)
        for t_, rows in ways.items():
            by = sum(ease((t - a) / (c - a)) * (1. - ease((t - d) / (e - d))) * np.array(way) for a, c, d, e, way in rows)
            if np.any(by):
                goals = out.hands[t_]
                out.hands[t_] = [(w, moved(b, r, t_, by)) for w, r in ([(1., goals)] if isinstance(goals, Reach) else goals)]
        return out
    return replace(clip, pose=pose)


def aside(clip, joint, by, begin, there, leave, end):
    """What rides on a joint swings out by (left, ahead, up) metres on its way."""
    inner = clip.things

    def things(b, t):
        out = inner(b, t)
        out[joint] = out[joint].copy()
        out[joint][:3, 3] += ease((t - begin) / (there - begin)) * (1. - ease((t - leave) / (end - leave))) * np.array((by[0], -by[1], by[2]))
        return out
    return replace(clip, things=things)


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


def TakeOff(b, S):
    """The left arm goes round in front of the crate and then takes it by the rope. The crate swings a hand's breadth clear of his back."""
    c = detour(b, m.TakeOff(b, S), l=[(.275, .40, .475, .60, (.05, .20, .05)), (.45, .575, .70, .95, (.08, -.02, -.05))])
    return aside(c, 'ik_hand_gun', (.04, -.08, 0.), .33, .41, .43, .55)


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
