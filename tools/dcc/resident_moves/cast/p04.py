"""04 · Den runner"""
from dataclasses import replace

import moves as m
from body import HOLD, Reach
from keys import Clip, Track

S = dict(squat=(0.57, 0.03, 63.24, 34.67, 0.61, 0.14), free='l', hang={t: replace(m.HANG, at=(.45, .14, -1.)) for t in 'lr'})


def Work(b, S):
    """Waits with the dispatch: a look along the wall to either side, a quick peek at the seal, and it is back under the coat."""
    peek = Reach(shift=(.0, .055, .075), spin=(-14., 0., 0.))
    k = Track(1.)
    k.at(0., hips=(0., 0., 0.), back=(0., 0., 0.), head=(0., 0., 0.), hands_r=HOLD, shrug_l=(0., 0.), shrug_r=(0., 0.))
    k.at(.08, head=(2., 0., -16.), back=(1., 0., -3.)).at(.16, head=(2., 0., -16.))
    k.at(.26, head=(1., 0., 22.), back=(2., 0., 5.), hips=(.010, 0., -.003)).at(.40, head=(1., 0., 24.), back=(2., 0., 5.))
    k.at(.52, hands_r=peek, head=(17., 0., 2.), back=(6., 0., 0.), shrug_l=(3., 5.), shrug_r=(3., 5.)).at(.64, hands_r=peek, head=(18., 0., 0.), back=(6., 0., 0.))
    k.at(.74, hands_r=HOLD, shrug_l=(0., 0.), shrug_r=(0., 0.)).at(.80, hips=(-.010, -.008, -.003), head=(4., 0., -4.), back=(2., 0., 0.))
    return Clip('Work', 156, k.pose, loop=True)
