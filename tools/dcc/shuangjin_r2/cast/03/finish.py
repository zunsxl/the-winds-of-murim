"""Let the shipwright's adze clear the advancing right thigh."""
from math import cos, pi

import finish_carry
import pose_clips

CLIPS = ('Walk',)


def angle(t):
    # The poll passes closest just before the right heel lands. Lead the
    # leg by a sixteenth of a cycle and ease back into the ordinary swing.
    return 2. * max(0., -cos(2. * pi * (t + 1. / 16.))) ** 4


def walk(w, t):
    pose_clips.bend(w, 'upperarm_r', (0., 1., 0.), angle(t))


def apply(ctx):
    finish_carry.key_walk(ctx, 'upperarm_r', angle)
