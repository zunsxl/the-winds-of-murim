"""03 · Shipwright"""
from dataclasses import replace

import moves as m
from body import HOLD, Reach
from cast.p01 import aside, detour
from keys import Clip, Track

HAFT = replace(m.ON_KNEE, at=(0., .13, .18), grip='own')            # the fist lies on the thigh and the haft across both
S = dict(bed_hands={'l': .06}, squat=(0.36, 0.02, 59.2, 72.0, 0.6, 0.09), free='l', hang={t: replace(m.HANG, at=(.53, .15, -.98)) for t in 'lr'}, lap={'r': HAFT})
LIFTED = Reach(shift=(.06, .10, .26), spin=(-62., 0., -20.), elbow=(.9, -.6, -.3))        # the head of the adze clears the knees


def over_lap(name):
    def make(b, S):
        c = getattr(m, name)(b, S)
        inner = c.pose

        def pose(t):
            out = inner(t)
            if not isinstance(out.hands['r'], Reach):
                out.hands['r'] = [(w, LIFTED if r is m.ABOVE else r) for w, r in out.hands['r']]
            return out
        return replace(c, pose=pose)
    return make


def stout(by, *names):
    """Both hands work farther in front of a broad body: by, in chest units."""
    def made(name):
        def make(b, S):
            c = getattr(m, name)(b, S)
            inner = c.pose

            def pose(t):
                out = inner(t)
                for t_, rows in out.hands.items():
                    rows = [(1., rows)] if isinstance(rows, Reach) else rows
                    out.hands[t_] = [(w, replace(r, at=(r.at[0], r.at[1] + by, r.at[2])) if r.at and r.space == 'chest' and r.at[1] > .35 else r) for w, r in rows]
                return out
            return replace(c, pose=pose)
        return make
    return [made(n) for n in names]


Eat, Sweep, Loaded, PickUp = stout(.10, 'Eat', 'Sweep', 'Loaded', 'PickUp')
SitDown, StandUp = over_lap('SitDown'), over_lap('StandUp')


def TakeOff(b, S):
    """The left hand keeps clear of the chest and sets the tool roll down by its strap."""
    c = detour(b, m.TakeOff(b, S), l=[(.05, .12, .16, .225, (.04, .10, 0.)), (.21, .285, .34, .49, (.15, -.04, -.02))])
    return aside(c, 'ik_hand_gun', (.06, .08, .10), .20, .255, .265, .31)


def Work(b, S):
    """Lifts the adze, sights along the edge and tries it with his thumb, then lets it sink again and measures the rigging with his eyes."""
    up = Reach(shift=(-.02, -.02, .16), spin=(-66., 0., -42.), elbow=(.8, -.9, -.3))
    thumb = lambda a: Reach(at=(.10 - a, .70, -.36), fingers=(-.80, .45, .30), palm=(-.10, -.30, .95), elbow=(.9, -.2, -.8), grip='rest')
    k = Track(1.)
    k.at(0., hips=(0., 0., 0.), back=(0., 0., 0.), head=(-6., 0., 8.), hands_r=HOLD, hands_l=HOLD)
    k.at(.24, hips=(-.014, 0., -.003), back=(4., 0., 3.), head=(6., 4., 0.), hands_r=up).at(.30, hands_l=thumb(0.))
    k.at(.40, hands_l=thumb(.05), head=(9., 5., 0.)).at(.50, hands_l=thumb(0.)).at(.56, hands_r=up, back=(4., 0., 3.), head=(8., 3., 0.))
    k.at(.70, hands_l=HOLD).at(.84, hips=(.010, 0., -.002), hands_r=HOLD, back=(0., 0., -2.), head=(-10., 0., -6.))
    return Clip('Work', 180, k.pose, loop=True)


def LieDown(b, S): return m.swept(b, S, m.LieDown(b, S))        # noqa: E704
