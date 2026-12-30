"""24 · Headland watchman"""
from dataclasses import replace

import numpy as np

import moves as m
from cast.p19 import Sweep, reaching  # noqa: F401  Sweep as wide as his, clear of the coat
from cast.p20 import Eat  # noqa: F401  the elbow stands off, here from the armour
from body import HOLD, HOLD_FLOOR, HOLD_HIPS, Reach
from keys import Clip, Track, ease

NEAR = Reach(shift=(.03, -.21, 0.), space='floor')         # seated: the glaive stands beside the knee
HANG = {t: replace(m.HANG, at=(.62, .22, -1.02), elbow=(.6, -1., 0.)) for t in 'lr'}        # beside the armour skirt
KNEE = {t: replace(m.ON_KNEE, at=(0., .150, .20)) for t in 'lr'}       # on top of the coat
# He sleeps sitting: lying down, his coat and armour skirt open over the legs and the hat's brim meets the bolster.
S = dict(squat=(0.45, 0.2, 60.27, 59.35, 0.12, 0.09), free='l', pole='r', on_hips='l', doze=True, hang=HANG, bare_lap=KNEE, lap={'r': NEAR, 'l': HOLD_HIPS}, rest_at=(.50, .20))


def planted(c, clear=lambda t: (0., 0., 0.)):
    """The glaive stays upright on the ground whatever the chest does. clear(t): how far it is carried out, ahead and up."""
    pose = c.pose

    def upright(t):
        out = pose(t)
        rows = [(1., out.hands['r'])] if isinstance(out.hands['r'], Reach) else out.hands['r']
        here = replace(HOLD_FLOOR, shift=clear(t))
        out.hands['r'] = [(k, here if r is HOLD else r) for k, r in rows]
        return out
    return replace(c, pose=upright)


def carried(c, ahead):
    """In a gait the glaive hangs clear of the ground and rises a little after the hips, as in the delivered walk."""
    return planted(c, lambda t: (.03, ahead, .035 - .008 * np.cos(4 * np.pi * t - .4)))


def wide(c):
    """The free elbow stands off from the waist."""
    pose = c.pose

    def off(t):
        out = pose(t)
        rows = [(1., out.hands['l'])] if isinstance(out.hands['l'], Reach) else out.hands['l']
        out.hands['l'] = [(k, replace(r, elbow=(1., .1, -.5)) if r.at else r) for k, r in rows]
        return out
    return replace(c, pose=off)


def lifted(c, high=.03):
    return planted(c, lambda t: (.02 * np.sin(np.pi * t), .04 * np.sin(np.pi * t), high * np.sin(np.pi * t)))


def Frail(b, S): return carried(m.Frail(b, S), .13)             # noqa: E704
def Snow(b, S): return carried(m.Snow(b, S), .08)               # noqa: E704
def SitDown(b, S): return lifted(m.SitDown(b, S))               # noqa: E704
def StandUp(b, S): return lifted(m.StandUp(b, S))               # noqa: E704
def DoorPush(b, S): return wide(planted(m.DoorPush(b, S)))      # noqa: E704
def DoorPull(b, S): return wide(planted(m.DoorPull(b, S)))      # noqa: E704
def DoorSlide(b, S): return wide(planted(m.DoorSlide(b, S)))      # noqa: E704
def GestureOut(b, S): return planted(reaching(m.GestureOut(b, S), 'l'))      # noqa: E704
def Salute(b, S): return planted(reaching(m.Salute(b, S), 'l'))                # noqa: E704
def StumbleF(b, S): return lifted(reaching(m.StumbleF(b, S), 'l'), .05)          # noqa: E704
def StumbleB(b, S): return lifted(reaching(m.StumbleB(b, S), 'l'), .05)          # noqa: E704
def StumbleL(b, S): return lifted(reaching(m.StumbleL(b, S), 'l'), .05)          # noqa: E704
def StumbleR(b, S): return lifted(reaching(m.StumbleR(b, S), 'l'), .05)          # noqa: E704


def drowsy(c, sunk):
    """His head sinks once he sits, and comes up before he rises. sunk(t): how far, 0 to 1."""
    pose = c.pose

    def heavy(t):
        out, w = pose(t), sunk(t)
        out.back = out.back[0] + 15. * w, out.back[1] + 1.5 * w, out.back[2]
        out.head = out.head[0] + 22. * w, out.head[1] + 3. * w, out.head[2]
        return out
    return replace(c, pose=heavy)


def LieDown(b, S): return drowsy(m.LieDown(b, S), lambda t: ease((t - .70) / .30))              # noqa: E704
def GetUp(b, S): return drowsy(m.GetUp(b, S), lambda t: ease(1. - t / .30))         # noqa: E704


def TakeOff(b, S):
    """The glaive is tipped level at the hip first and then laid down, or its butt would go through the ground."""
    c = m.TakeOff(b, S)
    down = .46
    rest = np.reshape(next(r for r in _rows(c.pose(down).hands['r'])).fixed, (4, 4))
    pose = c.pose

    def tipped(t):
        out = pose(t)
        if t < down:
            level = rest.copy()
            level[2, 3] += .72 * (1. - ease((t / down - .45) / .55))
            u = ease(t / down / .62)
            out.hands['r'] = [(1. - u, HOLD_FLOOR), (u, Reach(fixed=tuple(level.ravel()), elbow=(.8, -.7, .2)))]
        return out
    return replace(c, pose=tipped)


def _rows(hand):
    return [hand] if isinstance(hand, Reach) else [r for _, r in hand]


def Work(b, S):
    """Keeps watch: his eyes go along the water from one side to the other, the weight changes, the glaive is set down anew."""
    k = Track(1.)
    k.at(0., hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.20, hips=(.012, 0., -.002), back=(0., 0., 7.), head=(0., 0., 20.)).at(.32, back=(0., 0., 7.), head=(-2., 0., 22.))
    k.at(.58, hips=(-.030, 0., -.006), tilt=(0., -1.5, 0.), back=(1., 1.5, -6.), head=(1., 0., -20.)).at(.72, back=(1., 1.5, -6.), head=(-1., 0., -23.), hips=(-.030, 0., -.006))
    k.at(0., hands_l=HOLD_HIPS)
    return planted(Clip('Work', 180, k.pose, loop=True), lambda t: (0., 0., .035 * np.sin(np.pi * np.clip((t - .84) / .10, 0., 1.)) ** 2))
