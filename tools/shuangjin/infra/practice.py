"""Incise only intact limewash on the north face of the south practice wall.

The original grid follows the convexities of the plaster. UV coordinates here are
metres from the west end of the wall and metres above the survey zero.
"""
from __future__ import annotations

import numpy as np


def strikes(rng):
    """All 26 strokes in the original order, even where the plaster has fallen."""
    for _ in range(26):
        centre = np.array([2.2 + rng.random() * 6.5, 10.9 + rng.random() * 1.15])
        angle = rng.uniform(-.9, .9)
        yield centre, np.array([np.cos(angle), np.sin(angle)]), rng.uniform(.10, .34)


def groove(index, centre, along, length):
    """A tapered hollow between chipped lips. The incoming end bites deeper."""
    rng = np.random.default_rng(900 + index)
    width, depth = rng.uniform(.0038, .0057), rng.uniform(.0022, .0042)
    t = np.linspace(0., 1., 3 + int(length / .027))
    taper = np.sin(np.pi * t) ** .66 * rng.uniform(.75, 1.15, len(t)) * (1.25 - .5 * t)
    side = np.array([-along[1], along[0]])
    path = centre + (t[:, None] - .5) * length * along
    path += side * (rng.uniform(-.001, .001, len(t)) * taper)[:, None]
    a = rng.uniform(.8, 1.2, len(t))
    b = rng.uniform(.74, 1.12, len(t))
    across = np.column_stack([-1.58 * a, -.76 * a, np.zeros(len(t)), .77 * b, 1.56 * b])
    grid = path[:, None, :] + side * (across * width * taper[:, None])[:, :, None]
    relief = taper[:, None] * np.array([0., .00024, -depth, .00059, 0.])
    return np.vstack([path[0], grid[1:-1].reshape(-1, 2), path[-1]]), np.r_[0., relief[1:-1].ravel(), 0.]


class Coat:
    """Full cells only, so the original ragged edges and bare brick stay untouched."""
    def __init__(self, m, faces):
        self.index = np.array(faces)
        self.uv = q = np.array([m.fuv[j] for j in faces])
        self.faces = np.array([m.faces[j] for j in faces])
        self.origin = q.min((0, 1))
        self.cell = np.ptp(q[0], axis=0)
        lower = np.rint((q.min(1) - self.origin) / self.cell).astype(int)
        self.lookup = np.full(lower.max(0) + 1, -1, int)
        self.lookup[tuple(lower.T)] = np.arange(len(faces))

    def cells(self, q):
        return np.floor((q - self.origin) / self.cell).astype(int)

    def under(self, uv):
        # Reserve half a cell around the cut, preserving the edges of this patch
        # when the new triangles are fitted to the original corners.
        margin = .54 * self.cell
        a, b = self.cells(uv.min(0) - margin)
        c, d = self.cells(uv.max(0) + margin)
        if a < 0 or b < 0 or c >= self.lookup.shape[0] or d >= self.lookup.shape[1]:
            return None
        touch = self.lookup[a:c + 1, b:d + 1]
        return touch.ravel() if touch.min() >= 0 else None

    def sample(self, uv, values):
        """Interpolate position, colour or shelter on the original four corners."""
        idx = self.lookup[tuple(self.cells(uv).T)]
        weight = np.prod(1. - np.abs(self.uv[idx] - uv[:, None, :]) / self.cell, axis=-1)
        return (weight[..., None] * values[self.faces[idx]]).sum(1)


def score(m, faces, strokes):
    """Cut into the existing coat, keeping its old points and all surrounding edges."""
    from scipy.spatial import Delaunay

    if not len(faces):
        return 0
    coat = Coat(m, faces)
    picked, points, heights = [], [], []
    for i, args in enumerate(strokes):
        uv, relief = groove(i, *args)
        cells = coat.under(uv)
        if cells is not None:
            picked.extend(cells)
            points.append(uv)
            heights.append(relief)
    if not picked:
        return 0
    uv, relief = np.vstack(points), np.concatenate(heights)
    pos = coat.sample(uv, np.vstack(m.v))
    col = coat.sample(uv, np.vstack(m.c))
    pos[:, 1] += relief  # north is +Y. The centre recedes and the lips rise less than 1 mm.
    shadow = np.clip(-relief / .003, 0, 1)
    lip = np.clip(relief / .0005, 0, 1)
    col[:, 0] += .31 * shadow - .15 * lip
    col[:, 1] += .19 * shadow + .36 * lip
    col[:, 2] *= 1. - .85 * lip

    # Triangulate the touched cells together so intersecting cuts share one skin.
    # Wind clockwise in (east, up) to face the yard. Keep only this patch.
    picked = np.unique(picked)
    old, first = np.unique(coat.faces[picked], return_index=True)
    xy = np.vstack([coat.uv[picked].reshape(-1, 2)[first], uv])
    tri = Delaunay(xy).simplices[:, ::-1]
    base = coat.lookup[tuple(coat.cells(xy[tri].mean(1)).T)]
    tri = tri[np.isin(base, picked)]
    ref = np.r_[old, m.count + np.arange(len(uv))]
    remove = set(coat.index[picked])
    m.faces = [f for i, f in enumerate(m.faces) if i not in remove] + list(map(tuple, ref[tri].tolist()))
    m.fmat = [k for i, k in enumerate(m.fmat) if i not in remove] + [m.slots.index("Plaster_Lime")] * len(tri)
    m.fuv = [q for i, q in enumerate(m.fuv) if i not in remove] + list(xy[tri])
    m.v.append(pos)
    m.c.append(np.clip(col, 0, 1))
    m.count += len(pos)
    return len(points)
