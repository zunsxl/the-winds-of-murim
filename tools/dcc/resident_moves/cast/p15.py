"""15 · Martial instructor"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD, HOLD_FLOOR, Reach, euler, unit
from cast.p13 import clinging, folded, level, turning
from keys import Clip, Track, ease

SEATED = replace(HOLD_FLOOR, shift=(.02, -.20, 0.))            # she sets the staff down again beside her knee, or the arm would be at full stretch
S = dict(squat=(0.43, 0.29, 65.11, 61.47, 0.7, 0.13), free='l', pole='r', lap={'r': SEATED}, seat_apart=.15, seat_ahead=.10)


CLEAR = -.07, -.02, .034                                       # as in the delivered walk: the staff upright, off the ground and a little out from the leg


def planted(clip):
    """The staff stands on the ground. Where it is set down elsewhere, it is lifted a little on the way."""
    inner = clip.pose

    def pose(t):
        out = inner(t)
        rows = out.hands['r']
        rows = [(1., rows)] if isinstance(rows, Reach) else rows
        there = sum(w for w, r in rows if r is not HOLD)
        up = .16 * there * (1. - there)
        out.hands['r'] = [(w, replace(HOLD_FLOOR if r is HOLD else r, shift=tuple(np.add(r.shift, (0., 0., up))))) for w, r in rows]
        return out
    return replace(clip, pose=pose)


GRIP = Reach(tool=((.98, -.02, .58), (0., 0., 1.), 0.), space='floor', elbow=(.9, -.3, -.7), grip='fist', curl=.80)


def Work(b, S):
    """A slow drill step for the pupils to follow. The staff comes up level before the belt, rises with the breath to the chest, sinks, and stands again."""
    wrist, home = b.at['hand_r'], b.stance[b.rig.ids['hand_r']][:3, :3]
    shaft = home @ (b.hand['r'].point(.98, -.02, .5) - b.hand['r'].wrist) + wrist          # where it passes the right palm
    way, own = unit(np.array((-.01, -.02, 1.))), b.elbow['r'] * (-1., -1., 1.)
    staff = Track(1.)                                                                        # hips: where the right hand goes, tilt: how the staff turns
    staff.at(0., hips=(0., 0., 0.), tilt=(0., 0., 0.)).at(.06, hips=(0., 0., 0.), tilt=(0., 0., 0.))
    staff.at(.14, through=True, hips=(.05, .10, .07), tilt=(0., -12., 0.))
    staff.at(.34, hips=(.14, .27, -.12), tilt=(0., -82., 0.)).at(.40, hips=(.14, .27, -.12), tilt=(0., -82., 0.))
    staff.at(.58, hips=(.14, .30, .17), tilt=(0., -88., 0.)).at(.64, hips=(.14, .30, .17), tilt=(0., -88., 0.))
    staff.at(.78, hips=(.14, .27, -.10), tilt=(0., -80., 0.))
    staff.at(.90, through=True, hips=(.04, .08, .07), tilt=(0., -10., 0.)).at(.97, hips=(0., 0., 0.), tilt=(0., 0., 0.))
    body = Track(1.)
    body.at(0., hips=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.), share=(0., 0., 0.)).at(.06, share=(0., 0., 0.))
    body.at(.28, share=(1., 0., 0.)).at(.80, share=(1., 0., 0.)).at(.97, hips=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.), share=(0., 0., 0.))
    body.at(.36, hips=(0., .01, -.055), back=(3., 0., 0.), head=(3., 0., 0.)).at(.60, hips=(0., 0., -.012), back=(-3., 0., 0.), head=(-2., 0., 0.))
    body.at(.78, hips=(0., .01, -.05), back=(3., 0., 0.), head=(2., 0., 0.))

    def pose(t):
        out, now = body.pose(t), staff.pose(t)
        at, turned = np.array(now.hips), euler(*now.tilt)
        out.hands['r'] = replace(HOLD_FLOOR, shift=(-at[0], at[1], at[2]), spin=(now.tilt[0], -now.tilt[1], -now.tilt[2]),
                                  elbow=tuple((1. - out.share[0]) * own + out.share[0] * np.array((.8, -.2, -1.))))
        up, along = turned @ way, turned @ unit(np.array((-.45, -.90, 0.)))
        along = unit(along - up * (along @ up))
        palm = np.cross(along, up)
        x, y, z = turned @ (shaft - wrist) + wrist + (at[0], -at[1], at[2]) - .40 * up - b.centre
        grip = replace(GRIP, at=(x, -y, z), fingers=tuple(along * (1., -1., 1.)), palm=tuple(palm * (1., -1., 1.)))
        s = out.share[0]
        out.hands['l'] = [(1. - s, HOLD), (s, grip)]
        return out
    return turning(Clip('Work', 186, pose, loop=True), 'l', BESIDE, 4)


BESIDE = Reach(at=(.74, -.06, -.70), fingers=(-.10, .60, -.80), palm=(-1., .10, 0.), elbow=(.7, -1., 0.), grip='easy')      # the left hand on its way round the waist


def Salute(b, S):
    """The staff stays upright in the fist and comes before the chest, the left palm covers the fist, and the head bows to it."""
    fist = replace(HOLD_FLOOR, shift=(-.27, .22, .04), elbow=(1., .1, -.5))
    cover = Reach(at=(-.015, .412, 1.24), fingers=(-.30, .15, .95), palm=(-1., .10, -.2), elbow=(1., .1, -.4), space='floor', grip='rest')
    zero = dict(back=(0., 0., 0.), head=(0., 0., 0.))
    k = Track().at(0., hands_l=HOLD, hands_r=HOLD_FLOOR, **zero).at(.34, hands_l=cover, hands_r=fist, **zero)
    k.at(.48, back=(9., 0., 0.), head=(8., 0., 0.)).at(.58, back=(9., 0., 0.), head=(8., 0., 0.))
    k.at(.68, hands_l=cover, hands_r=fist, **zero).at(1., hands_l=HOLD, hands_r=HOLD_FLOOR)
    return turning(Clip('Salute', 96, k.pose), 'l', BESIDE, 4)


def TakeOff(b, S):
    """The left hand comes from behind the back before she bends."""
    clip = folded(b, m.TakeOff(b, S), (.18, .40), (.60, .95))
    inner = clip.pose

    def pose(t):
        out, s = inner(t), ease(t / .22)
        if s < 1.:
            rows = out.hands['l']
            out.hands['l'] = [(1. - s, HOLD)] + [(s * w, r) for w, r in ([(1., rows)] if isinstance(rows, Reach) else rows)]
        return out
    return turning(replace(clip, pose=pose), 'l', BESIDE, 4)


def _stands(name, slower=1.):
    def make(b, S):
        c = getattr(m, name)(b, S)
        return planted(replace(turning(c, 'l', BESIDE, 4), frames=round(slower * c.frames)))
    return make


def _carried(name):
    return lambda b, S: level(b, getattr(m, name)(b, S), 'r', move=lambda t: CLEAR)


def _unshaken(name):
    """She is hard to unbalance: the left hand stays where it is, the staff comes off the ground and stands again."""
    return lambda b, S: level(b, clinging(S, getattr(m, name)(b, S)), 'r', move=lambda t: np.array((-.05, -.03, .10)) * np.sin(np.pi * t) ** 2)


globals().update({n: _stands(n) for n in ('SitDown', 'StandUp')}, Frail=_carried('Frail'), Snow=_carried('Snow'),
                 **{n: _stands(n, 1.35) for n in ('DoorPush', 'DoorPull', 'DoorSlide', 'GestureOut')},
                 **{n: _unshaken(n) for n in ('StumbleF', 'StumbleB', 'StumbleL', 'StumbleR')})
