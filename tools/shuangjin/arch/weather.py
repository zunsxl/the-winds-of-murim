"""Finishing coat of vertex colour for a whole building: splash, tide, drip shelter, soot, moss."""
from __future__ import annotations

import numpy as np

from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.arch.geo import Noise


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def finish(m: Mesh, covers=(), rooms=(), grade=0.0, damp=.3, age=.5, hearths=(), keep=(), seed=0) -> None:
    """covers: (x0, x1, y0, y1, eave z). rooms: (x0, x1, y0, y1, z0, z1) dry volumes. grade: ground height, number or f(x, y).
    hearths: (x, y, z). keep: vertex ranges (roofs) whose shelter value is already right."""
    pos, col = np.vstack(m.v), np.vstack(m.c)
    x, y, z = pos.T
    fixed = np.zeros(len(pos), bool)
    for r in keep:
        fixed[r.start:r.stop] = True
    dry = np.zeros(len(pos))
    inside = np.zeros(len(pos), bool)
    for x0, x1, y0, y1, z0, z1 in rooms:
        inside |= (x > x0) & (x < x1) & (y > y0) & (y < y1) & (z > z0 - .06) & (z < z1)
    for x0, x1, y0, y1, ze in covers:
        e = np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))
        dry = np.maximum(dry, np.where(z < ze + .5, smooth((e - .08 - .17 * np.clip(ze - z, 0, 9)) / .45), 0))
    dry = np.where(inside, 1.0, dry)
    col[:, 3] = np.where(fixed, col[:, 3], np.maximum(col[:, 3], dry))
    g = grade(x, y) if callable(grade) else grade
    up = np.clip(z - g, 0, 99)
    n = Noise(f"{seed}s", 1.7)(x, y, z) * .5 + .5
    out = (~inside) & (~fixed) & (col[:, 3] < .98)
    splash = np.exp(-up / (.32 + .5 * damp)) * (.45 + .45 * n) * (.55 + .7 * damp)
    col[:, 0] += np.where(out, splash, 0) + np.where(out, .10 * n * age, 0)
    col[:, 2] += np.where(out, np.exp(-up / .42) * np.clip(n * 1.7 - .55, 0, 1) * (.35 + .9 * damp), 0)
    if damp > .55:  # tide line
        col[:, 0] += np.where(out, .35 * smooth((1.05 + .25 * n - up) / .25), 0)
    for hx, hy, hz in hearths:
        d = np.sqrt((x - hx) ** 2 + (y - hy) ** 2)
        col[:, 0] += np.where(inside, .55 * np.exp(-d / 1.3) * np.clip(.35 + (z - hz) / 2.6, 0, 1), 0)
    m.v, m.c = [pos], [np.clip(col, 0, 1)]
