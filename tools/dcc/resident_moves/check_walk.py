"""The delivered stance and walk of a resident without Blender: the reference that check.py measures every other movement against.

The packed clips came from pose_clips.py. This feeds the same formula from the dump, with the walk settings of cast/<NN>/pose.json
and the walk() of cast/<NN>/finish.py. What a finish script changes only in the packed keys is not in here.
"""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shuangjin_r2'))
import core  # noqa: E402
import pose_clips  # noqa: E402
import pose_rig as maths  # noqa: E402

# core puts the folders of the two model passes first, and some names (check, hang) live in more than one of them.
while str(HERE) in sys.path:
    sys.path.remove(str(HERE))
sys.path.insert(0, str(HERE))

FRAMES = 34                                                # of the delivered walk, without the repeated last key
DOWN = .6                                                  # share of the cycle that a sole stays on the ground


class Stand(pose_clips.Stand):
    """pose_clips.Stand from a Person instead of a Blender scene."""

    def __init__(self, person):
        self.rig = rig = person.start()
        self.pole = None
        gear = person.parts.get('Equipment')
        for prop in core.settings(person.i, 'pose').get('props', {}).values():
            if prop.get('planted') and 'carry' in prop and gear is not None:
                side = prop['hand']
                self.pole = pose_clips.Pole(rig, side, gear.v[gear.held == 1 + (side == 'r')], **prop['carry'])
        self.turns, self.moves = rig.turns.copy(), rig.moves.copy()
        self.helpers = [n for n in rig.names if n.startswith('aux_')]
        self.legs, self.heel = {}, {}
        self.finish_walk = getattr(core.hook(person.i, 'finish'), 'walk', None)
        body = person.parts['Body']
        for tail in 'lr':
            joints = [f'{k}_{tail}' for k in ('thigh', 'calf', 'foot', 'ball')]
            points = [rig.posed(j).copy() for j in joints]
            toe = points[3] - points[2]
            self.legs[tail] = joints, points, [rig.rotation(j).copy() for j in joints], \
                maths.unit((toe[0], toe[1], 0.)), np.linalg.norm(points[1] - points[0]), np.linalg.norm(points[2] - points[1])
            mine = (np.isin(body.ids, [rig.ids['foot_' + tail], rig.ids['ball_' + tail]]) * body.w).sum(axis=1) > .5
            sole = rig.skin(body.v[mine], body.ids[mine], body.w[mine])
            sole = sole[sole[:, 2] < .012]
            self.heel[tail] = float(max(.05, -((sole - points[2]) @ self.legs[tail][3]).min())) if len(sole) else .058


def walk(person, frames=FRAMES, step=None):
    """(joint motions by frame, centimetres of ground in one cycle) of the delivered walk."""
    asked = dict(core.settings(person.i, 'pose').get('clips', {}).get('walk', {}))
    if step is not None:
        asked['step'] = step
    stand = Stand(person)
    out = np.array([pose_clips.walk(stand, k / frames, **asked).world().copy() for k in range(frames)])
    person.start()
    return out, 100. * asked.get('step', .46) / DOWN


def stance(person):
    return person.start().world().copy()
