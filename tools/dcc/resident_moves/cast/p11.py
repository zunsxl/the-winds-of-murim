"""11 · Yamen constable"""
from dataclasses import replace

import moves as m
from body import HOLD, Reach
from cast.p07 import bowing, laid, remade
from keys import Clip, Track
from pose_rig import SIDES

SIDE = replace(m.HANG, at=(.47, .13, -1.))
S = dict(squat=(0.63, 0.06, 54.21, 65.44, 0.02, 0.09), free='r', hang={'l': SIDE, 'r': SIDE}, seat_ahead=.12)


def TakeOff(b, S):
    """The left hand is on the scabbard already. It sets the saber down flat on that side."""
    return bowing(remade(m.TakeOff, lambda t, r: HOLD), 10., 8., rest={'r': m.ON_KNEE})(b, dict(S, free='l', rest_load=laid(b)))


def door(b, S, name, frames, keys, turns):
    """High shoulders and short arms: sinks and leans to bring a palm to the leaf at 1.05 m, or it would end inside the coat.
    keys: (time, out, ahead) in metres. turns: of the back, for the right hand."""
    a, c = keys[0][0], keys[-1][0]
    turns = [-SIDES[S['free']] * v for v in turns]
    keys = [(t, Reach(at=(out, ahead, m.DOOR), space='floor', grip='rest', fingers=(-.12, .85, .55), palm=(0., .55, -.85), elbow=(.9, -.5, -.5)))
            for t, out, ahead in keys]
    return m.action(b, S, name, frames, keys, back=[(a, (17., 0., turns[0])), (c, (17., 0., turns[1]))], head=[(a, (-9., 0., 0.)), (c, (-9., 0., 0.))],
                    hips=[(a, (0., -.03, -.06)), (c, (0., -.02, -.06))])


def DoorPush(b, S): return door(b, S, 'DoorPush', 54, [(.30, .20, .37), (.38, .20, .37), (.68, .18, .48)], (0., 7.))         # noqa: E704
def DoorSlide(b, S): return door(b, S, 'DoorSlide', 56, [(.28, .12, .44), (.38, .12, .44), (.74, .31, .37)], (3., -8.))       # noqa: E704


def Work(b, S):
    """Keeps the gate: looks along the street, feels for the token on the belt, looks the other way. The left hand stays on the scabbard."""
    token = Reach(at=(.24, .45, -.93), fingers=(-.45, .10, -.88), palm=(-.25, -1., 0.), elbow=(.9, -.6, -.2), grip='rest')
    k = Track(1.)
    k.at(0., hands_r=m.keep(S, 'r'), hands_l=m.keep(S, 'l'), back=(0., 0., 0.), head=(0., 0., 0.), hips=(0., 0., 0.))
    k.at(.16, back=(0., 0., -5.), head=(1., 0., -24.), hips=(-.014, 0., -.001)).at(.30, back=(0., 0., -5.), head=(1., 0., -24.), hips=(-.014, 0., -.001))
    k.at(.30, hands_r=m.keep(S, 'r')).at(.42, hands_r=token, head=(5., 0., -6.), back=(1., 0., 0.)).at(.52, hands_r=token)
    k.at(.60, back=(0., 0., 5.), head=(1., 0., 22.), hips=(.014, 0., -.001)).at(.66, hands_r=m.keep(S, 'r'))
    k.at(.80, back=(0., 0., 5.), head=(1., 0., 22.), hips=(.014, 0., -.001))
    return Clip('Work', 180, k.pose, loop=True)
