"""Cloth and flesh rest on a seat or bed instead of passing through it.

No joint moves the back of a coat, so the game's surfaces do it: while somebody sits or lies, every point under the top and
over its footprint is raised onto the top. This is the same rule in NumPy, for previews and checks.
"""
from dataclasses import dataclass

import numpy as np

GAP = .001                      # metres above the top, so that nothing flickers


@dataclass(frozen=True)
class Top:
    """A level rectangle that carries: middle (x, y), height, half sizes, turned to the left by yaw degrees."""
    x: float
    y: float
    z: float
    half_x: float
    half_y: float
    yaw: float = 0.

    def over(self, points):
        a = np.radians(self.yaw)
        dx, dy = points[:, 0] - self.x, points[:, 1] - self.y
        u, v = np.cos(a) * dx + np.sin(a) * dy, -np.sin(a) * dx + np.cos(a) * dy
        return (abs(u) <= self.half_x) & (abs(v) <= self.half_y)


def settle(points, top):
    """Points after the surface rule. The whole height below the top counts, down to the ground."""
    if top is None:
        return points
    out = points.copy()
    low = top.over(points) & (points[:, 2] < top.z + GAP)
    out[low, 2] = top.z + GAP
    return out
