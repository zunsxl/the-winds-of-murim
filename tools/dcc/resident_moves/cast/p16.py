"""16 · Caravan escort"""
from dataclasses import replace

import numpy as np

import moves as m
from body import Reach
from cast.p13 import turning
from keys import Clip, Track

PALM = {'r': replace(m.ON_KNEE, at=(.04, .17, .24))}                       # above the thick coat panel
S = dict(squat=(0.43, 0.1, 64.48, 67.13, 0.13, 0.11), free='r', seat_apart=.12, seat_ahead=.10, lap=PALM, bare_lap=PALM)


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


def TakeOff(b, S):
    """The left hand, which rests on the sword anyway, lays it down on that side."""
    points = m.own_points(b, 'Load')[0]
    return m.TakeOff(b, dict(S, free='l', rest_load=m.flat_turn(points, np.eye(3), 'lying')))
