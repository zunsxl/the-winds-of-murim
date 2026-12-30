"""17 · Orchard grower"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, Reach
from keys import Clip, Track, ease

S = dict(squat=(0.55, 0.09, 52.5, 25.0, 0.0, 0.17), free='l', doze=True, seat_ahead=.10, bare_lap={t: replace(m.ON_KNEE, at=(.02, .155, .19)) for t in 'lr'})


def Work(b, S):
    """Judging a persimmon: up under the brim, turned for a bruise, a sniff, and then held out with a nod. The left hand keeps the rope."""
    k = Track(1.)
    fruit = lambda out, ahead, up, yaw=0., lean=0.: Reach(shift=(out, ahead, up), spin=(0., lean, yaw))
    k.at(0., hands_l=HOLD, hands_r=HOLD, head=(0., 0., 0.), back=(0., 0., 0.), hips=(0., 0., 0.))
    k.at(.20, hands_r=fruit(-.10, -.03, .20, 0.), head=(9., 0., -4.), back=(2., 0., 0.), hips=(.008, 0., -.002))
    k.at(.30, hands_r=fruit(-.10, -.03, .20, -24., 8.), head=(10., 4., -5.)).at(.42, hands_r=fruit(-.10, -.03, .20, 20., -8.), head=(10., -3., -3.))
    k.at(.54, hands_r=fruit(-.13, -.02, .27), head=(12., 0., -2.), back=(5., 0., 0.)).at(.62, hands_r=fruit(-.13, -.02, .27), head=(9., 0., -2.), back=(4., 0., 0.))
    k.at(.80, hands_r=fruit(.0, .07, .02), head=(-3., 0., 2.), back=(3., 0., 0.), hips=(-.006, .01, -.002)).at(.87, hands_r=fruit(.0, .07, .02), head=(5., 0., 2.))
    return Clip('Work', 174, k.pose, loop=True)


def nodding(S, clip, sunk):
    """She sleeps where she sits. sunk(t): how far the head and back have gone down to where Sleep holds them."""
    inner = clip.pose

    def pose(t):
        out, w = inner(t), sunk(t)
        for name, low in (('back', (S['seat_back'] + 15., 1.5, 0.)), ('head', (22., 3., 0.))):
            setattr(out, name, tuple((1. - w) * np.array(getattr(out, name)) + w * np.array(low)))
        return out
    return replace(clip, pose=pose, frames=clip.frames + 14)


def LieDown(b, S):
    return nodding(S, m.LieDown(b, S), lambda t: ease((t - .72) / .28))


def GetUp(b, S):
    return nodding(S, m.GetUp(b, S), lambda t: 1. - ease(t / .26))


def led(clip, change, sides='lr'):
    """The same move with the goals of these hands changed: change(rows, t) -> rows, a row is (weight, Reach)."""
    inner = clip.pose

    def pose(t):
        out = inner(t)
        out.hands = {**out.hands, **{t_: change([(1., out.hands[t_])] if isinstance(out.hands[t_], Reach) else out.hands[t_], t) for t_ in sides}}
        return out
    return replace(clip, pose=pose)


ROUND_THIGH = replace(m.ABOVE, at=(.68, .50, -.62))                       # her trousers are as wide as a barrel in the squat


def by_the_handle(b, clip):
    """As the hamper comes round the hip the left hand takes the near handle and goes down with it. The shared move meets it only on the ground, between the handles."""
    points, path = m.own_points(b, 'Load')[0], {}
    for f in range(20, 66):                                                # frames. The hand has no influence on this path
        clip.solve(b, f)
        path[f] = clip.things(b, f / clip.frames)['ik_hand_gun']
    b.rolls = {}
    lying = points @ path[65][:3, :3].T + path[65][:3, 3]
    high = np.flatnonzero(lying[:, 2] > lying[:, 2].max() - .035)
    near = points[high[lying[high, 0].argmin()]]
    way = np.array([q[:3, :3] @ near + q[:3, 3] - b.centre + (0., 0., .02) for q in path.values()])

    def take(rows, t):
        f = t * clip.frames
        w = ease((f - 26.) / 14.) * (1. - ease((f - 58.) / 8.))
        if w > 0.:
            x, y, z = (float(np.interp(f, list(path), way[:, n])) for n in range(3))
            rows = [(k * (1. - w), r) for k, r in rows] + [(w, Reach(at=(x, -y, z), fingers=(.15, 1., -.25), palm=(0., 0., -1.), elbow=(.9, -.6, .1), space='floor', grip='rest'))]
        return rows
    return led(clip, take, 'l')


def TakeOff(b, S):
    """On the way to the knee and up from the ground the hands go round the thighs."""
    def change(rows, t):
        if len(rows) == 2 and rows[0][1] != rows[1][1] and (t > .79 or any(r.space == 'knee' for _, r in rows)):
            bow = 2. * max(rows[0][0], 0.) * max(rows[1][0], 0.)
            rows = [(k * (1. - bow), r) for k, r in rows] + [(bow, ROUND_THIGH)]
        return rows
    return led(by_the_handle(b, m.TakeOff(b, S)), change)


def PickUp(b, S):
    """The open hands reach for the bundle in front of the knees. The shared way there is made for an upright chest."""
    return led(m.PickUp(b, S), lambda rows, t: [(k, replace(r, at=(.60, .85, -.10)) if r.grip == 'open' else r) for k, r in rows])
