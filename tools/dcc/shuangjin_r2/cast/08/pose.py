"""08's right hand closes on the real cooking chopsticks.

pose_props gives every thing it makes a round body for the fingers. Two sticks side by side are three times as wide as they are
thick, so the thumb stopped 3.9 mm in front of them, and the pose log, which measures against the round body, said 0.19.
"real": true in pose.json is only read for things from the first pass.
"""
import numpy as np

import pose_hand as hands
import pose_props


class Sticks(hands.Lathe):
    """The rod that the grip aims at, with the distance to the real sticks."""

    def __init__(self, rod, shape):
        self.origin, self.axis, self.rows, self.shape = rod.origin, rod.axis, rod.rows, shape

    def distance(self, points):
        return self.shape.distance(points)

    def moved(self, m):
        return Sticks(hands.Lathe.moved(self, m), self.shape.moved(m))


def before(ctx, spec):
    make = pose_props.MAKERS['chopsticks']
    if getattr(make, 'real', False):
        return

    def sticks(size=1.):
        parts, rod = make(size)
        points, triangles = [], []
        for part in parts:
            start = len(points)
            points += [tuple(v) for v in part.verts]
            for f in part.faces:
                f = [k for k in f if k >= 0]
                triangles += [(start + f[0], start + f[k], start + f[k + 1]) for k in range(1, len(f) - 1)]
        return parts, Sticks(rod, hands.Shape(np.array(points, 'd'), np.array(triangles, 'i')))

    sticks.real = True
    pose_props.MAKERS['chopsticks'] = sticks
