"""22 · Temple attendant"""
from dataclasses import replace

import numpy as np

import moves as m
from cast.p19 import Sweep, late  # noqa: F401  Sweep as wide as his, clear of the robe
from cast.p24 import wide
from body import HOLD, Reach
from keys import Clip, Track

LAP = {t: Reach(shift=(0., .04, .18)) for t in 'lr'}         # bell and sleeve ends hang clear of his lap
HANG = {'l': replace(m.HANG, at=(.58, .18, -1.06), elbow=(.25, -1., 0.)), 'r': replace(m.HANG, at=(.49, .18, -1.06), elbow=(.25, -1., 0.))}         # past the case of incense sticks and the robe
S = dict(squat=(0.44, 0.06, 66.0, 56.08, 0.56, 0.11), free='l', lap=LAP, hang=HANG, rest_at=(.24, .25))


def plumb(c):
    """The bell hangs straight down however far he bends, and both hands give way to it together."""
    pose = c.pose

    def upright(t):
        out = pose(t)
        bend = out.tilt[0] + out.back[0]
        for s in 'lr':
            rows = [(1., out.hands[s])] if isinstance(out.hands[s], Reach) else out.hands[s]
            out.hands[s] = [(k, replace(r, spin=(r.spin[0] - bend * (s == 'r'), *r.spin[1:]), shift=(r.shift[0], r.shift[1] + .0012 * max(bend, 0.), r.shift[2] + .0030 * max(bend, 0.))))
                            if r.at is None and r.fixed is None and r.space == 'chest' else (k, r) for k, r in rows]
        return out
    return replace(c, pose=upright)


def Frail(b, S): return plumb(m.Frail(b, S))                    # noqa: E704
def Snow(b, S): return plumb(m.Snow(b, S))                      # noqa: E704
def DoorPush(b, S): return wide(m.DoorPush(b, S))               # noqa: E704
def DoorPull(b, S): return wide(m.DoorPull(b, S))               # noqa: E704
def DoorSlide(b, S): return wide(m.DoorSlide(b, S))             # noqa: E704
def TakeOff(b, S): return late(m.TakeOff(b, S), 'r')            # noqa: E704
def SitDown(b, S): return plumb(m.SitDown(b, S))                # noqa: E704
def Sit(b, S): return plumb(m.Sit(b, S))                        # noqa: E704
def StandUp(b, S): return plumb(m.StandUp(b, S))                # noqa: E704
def StumbleF(b, S): return plumb(m.StumbleF(b, S))              # noqa: E704
def StumbleB(b, S): return plumb(m.StumbleB(b, S))              # noqa: E704


def Salute(b, S):
    """Bows over joined palms. The bell cord hangs over the hand between them."""
    c = m.joined_palms(b, {**S, 'free': 'l'})
    return plumb(c)


def Work(b, S):
    """Rings the bell three times before the altar, lets it fade and bows his head."""
    k = Track(1.)
    k.at(0., back=(0., 0., 0.), head=(0., 0., 0.), hands_r=HOLD, hands_l=HOLD)
    ready = np.array((0., .03, .07))
    k.at(.12, hands_r=Reach(shift=tuple(ready)), hands_l=Reach(shift=tuple(ready)), head=(-8., 0., 0.))
    for n in range(3):
        k.at(.18 + .13 * n, hands_r=Reach(shift=tuple(ready + (0., .035, .008)), spin=(-15., 0., 0.)))
        k.at(.225 + .13 * n, hands_r=Reach(shift=tuple(ready + (0., -.005, -.004)), spin=(11., 0., 0.)))
    k.at(.56, hands_r=Reach(shift=tuple(ready)), hands_l=Reach(shift=tuple(ready)), head=(-6., 0., 0.))
    k.at(.72, back=(9., 0., 0.), head=(10., 0., 0.), hands_r=HOLD, hands_l=HOLD).at(.82, back=(9., 0., 0.), head=(10., 0., 0.))
    return plumb(Clip('Work', 174, k.pose, loop=True))
