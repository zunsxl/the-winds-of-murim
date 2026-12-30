"""16 · Caravan escort"""
from dataclasses import replace

import numpy as np

import moves as m
from body import HOLD_HIPS, Reach, euler
from cast.p13 import turning
from keys import Clip, Track, ease

PALM = {'r': replace(m.ON_KNEE, at=(.04, .17, .24))}                       # above the thick coat panel
S = dict(squat=(0.5, 0.25, 59.13, 69.43, 0.0, 0.12), free='r', seat_apart=.12, seat_ahead=.10, lap=PALM, bare_lap=PALM)


def Work(b, S):
    """Watching the road for his caravan: a look to the left, a tug at the dusty scarf, a look to the right. The left hand never leaves the sword."""
    k = Track(1.)
    scarf = Reach(at=(-.02, .33, -.04), fingers=(-.72, .10, .68), palm=(-.15, -1., .0), elbow=(.35, -.1, -1.), grip='tucked')
    tug = Reach(at=(.00, .36, -.12), fingers=(-.76, .10, .62), palm=(-.15, -1., .0), elbow=(.35, -.1, -1.), grip='tucked')
    k.at(0., hands_l=m.keep(S, 'l'), hands_r=m.keep(S, 'r'), hips=(0., 0., 0.), tilt=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.))
    k.at(.14, head=(-2., 0., 20.), back=(0., 0., 5.)).at(.28, head=(-2., 0., 22.), back=(0., 0., 6.), hands_r=m.keep(S, 'r'))
    k.at(.42, hands_r=scarf).at(.48, hands_r=tug, head=(4., 0., 2.), back=(1., 0., 0.)).at(.54, hands_r=scarf).at(.60, hands_r=tug, head=(3., -3., -2.))
    k.at(.50, hips=(-.014, 0., -.002), tilt=(0., -.8, 0.))
    k.at(.76, hands_r=m.keep(S, 'r'), head=(-2., 0., -24.), back=(0., 0., -5.)).at(.88, head=(-2., 0., -24.), back=(0., 0., -5.))
    return turning(Clip('Work', 180, k.pose, loop=True), 'r', ASIDE, 3)


# He stands half turned, with the right shoulder back. At a door he turns it to the front, or the hand would not get past his own belt.
SQUARE = 16.


def _door(name, frames, rows, **hand):
    """rows: (share of the clip, (out, ahead) of the palm in metres, lean)."""
    def make(b, S):
        reach = lambda at: Reach(at=(*at, m.DOOR), space='floor', grip='rest', elbow=(.7, -.5, -.8), **hand)
        return turning(m.action(b, S, name, frames, [(t, reach(at)) for t, at, _ in rows], back=[(t, (lean, 0., SQUARE)) for t, _, lean in rows],
                                head=[(t, (0., 0., -.6 * SQUARE)) for t, *_ in rows]), 'r', ASIDE, 3)
    return make


FLAT = dict(fingers=(-.12, .72, .68), palm=(0., .68, -.72))
DoorPush = _door('DoorPush', 58, [(.30, (.13, .33), 6.), (.38, (.13, .33), 6.), (.68, (.13, .375), 14.)], **FLAT)
DoorPull = _door('DoorPull', 58, [(.30, (.13, .46), 12.), (.40, (.13, .46), 12.), (.72, (.24, .32), 0.)], fingers=(-.47, .78, -.41), palm=(-.86, -.51, 0.))
DoorSlide = _door('DoorSlide', 58, [(.28, (.11, .345), 9.), (.38, (.11, .345), 9.), (.74, (.33, .34), 7.)], **FLAT)
ASIDE = Reach(at=(.52, .42, -.62), fingers=(-.25, .75, -.55), palm=(-1., -.1, -.2), elbow=(.6, -.7, -.7), grip='easy')     # round the coat on the way up


RING = np.array((.215, -.04, 1.01))                                       # where the sword hangs from the belt, in the stance
PRESSED = 28., -14., 0.                                                 # pitch and lean to the outside round that while he sits: 46 mm off the ground and off the stool


def _pressed(name, share):
    """The hand presses the hilt down and forward, so that the end of the scabbard comes up from the ground behind the stool.

    share(t): how far. The sword goes on a joint of its own, because on the body it can only turn with the hips.
    """
    def make(b, S):
        clip = getattr(m, name)(b, S)
        inner, (points, ids, w) = clip.pose, m.own_points(b, 'Load')
        hand, stance = b.at['hand_l'], b.stance[b.rig.ids['pelvis']]

        def pose(t):
            out, turned = inner(t), tuple(share(t) * np.array(PRESSED))
            x, y, z = euler(*turned) @ (hand - RING) + RING - hand
            out.hands['l'] = replace(HOLD_HIPS, shift=(x, -y, z), spin=turned)
            return out

        def things(b, t):
            hips = b.rig.world()[b.rig.ids['pelvis']] @ np.linalg.inv(stance)
            press = np.eye(4)
            press[:3, :3] = euler(*(share(t) * np.array(PRESSED)))
            press[:3, 3] = RING - press[:3, :3] @ RING
            return {'ik_hand_gun': hips @ press @ np.linalg.inv(hips) @ m.rigid(points, b.rig.skin(points, ids, w))}
        return replace(clip, pose=pose, aside=(0., 1.), carry={'ik_hand_gun': 'Load'}, things=things)
    return make


SitDown = _pressed('SitDown', lambda t: ease((t - .30) / .50))
Sit = _pressed('Sit', lambda t: 1.)
StandUp = _pressed('StandUp', lambda t: 1. - ease((t - .18) / .52))


def PickUp(b, S):
    """His coat stands up over the knees. So the legs straighten sooner and the bundle passes above it, and on the way down the hands keep off his shoulders."""
    clip = m.PickUp(b, S)
    inner = clip.pose

    def pose(t):
        out, w = inner(t), np.sin(np.pi * np.clip((t - .50) / .46, 0., 1.)) ** 2
        out.hips = out.hips[0], out.hips[1] - .03 * w, out.hips[2] + .10 * w
        for t_ in 'lr':
            rows = [(1., out.hands[t_])] if isinstance(out.hands[t_], Reach) else out.hands[t_]
            rows = [(k, replace(r, at=(.60, .85, -.10)) if r.grip == 'open' else r) for k, r in rows]          # shared: made for an upright chest
            out.hands[t_] = [(k, replace(r, at=tuple(np.add(r.at, np.array((0., .05, .10)) * w / (b.arm if r.space == 'chest' else 1.))))) for k, r in rows]
        return out
    return replace(clip, pose=pose, frames=84)


def TakeOff(b, S):
    """The left hand, which rests on the sword anyway, lays it down on that side."""
    points = m.own_points(b, 'Load')[0]
    return m.TakeOff(b, dict(S, free='l', rest_load=m.flat_turn(points, np.eye(3), 'lying')))
