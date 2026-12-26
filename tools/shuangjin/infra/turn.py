"""The paving where the bank walk turns out of the west gallery, E272-278 / S256-270.

Laid as two straight streets the turn is a mitre: one diagonal joint across the floor, wedge stones on both sides of it
and a rounded corner cut into the court apron. On the way back from the yard (SJ-02 stop 5) that joint is the strongest line
in view and it runs into the wall. Here the courses go round the inside corner instead. A worn band as wide as the spine of
the bank walk, between two border courses, leaves the gallery, turns and carries on to the bend at S271.

Only whole stones are exchanged, after the tile is laid. Every other stone keeps its place, tilt and colour, so the pieces
seated on this tile stay where they were measured.
"""
from __future__ import annotations

import numpy as np

from tools.shuangjin.infra import stone as st

TILE = "SM_Paving_06_06"
LEVEL = 10.0
CORNER = np.array([276.0, 261.0])  # the inside corner of the 4 m walk
EAST, SOUTH = 277.72, 270.395      # cross joints of the courses that stay: gallery edge and the last row before the bend
APRON = ((271.91, 256.415, 272.464), (272.464, 255.851, 273.127), (273.127, 256.790, 273.65))  # e0, s0, e1 of the court courses cut by the old corner
WIDTHS = (0., .70, 1.26, 1.54, 2.46, 2.74, 3.37, 4.)  # courses out from the inside corner
KIND = ("floor", "floor", "border", "tread", "border", "floor", "floor")
JOINT = .006


def region(e, s):
    """True where the old stones make way: the walk itself and the three apron stones its rounded corner had cut."""
    walk = (e > 271.9) & (s > 257) & (((e < 276) & (s < SOUTH)) | ((e < EAST) & (s < 261)))
    for e0, s0, e1 in APRON:
        walk |= (e > e0) & (e < e1) & (s > s0) & (s <= 257.4)
    return walk


def courses():
    """{kind: plan quads} for the whole turn."""
    rng = np.random.default_rng(259)
    out = {"floor": [], "border": [], "tread": []}

    def add(quad, kind):
        q = np.array(quad, float)
        q = st.shrink(q if st.area(q) > 0 else q[::-1], JOINT)
        out[kind].append(q)

    # round the corner: square stones at the heel and in the outer angle, true arcs between them
    angle = np.radians([0, 15, 30, 45, 60, 75, 90])
    ray = np.stack([np.cos(angle), np.sin(angle)], 1)
    box = ray / np.max(ray, axis=1, keepdims=True)
    rings = [WIDTHS[1] * box, *(w * ray for w in WIDTHS[2:6]), (WIDTHS[5] * ray + 4 * box) / 2, 4 * box]
    add([CORNER - WIDTHS[1], CORNER - (0, WIDTHS[1]), CORNER, CORNER - (WIDTHS[1], 0)], "floor")
    for kind, a, b in zip(KIND[1:], rings, rings[1:]):
        for j in range(len(angle) - 1):
            add(CORNER - np.array([a[j], b[j], b[j + 1], a[j + 1]]), kind)
    # the two straight lengths, joints broken from course to course
    for k, (r0, r1) in enumerate(zip(WIDTHS, WIDTHS[1:])):
        east = [CORNER[0], CORNER[0] + (.74, .98)[k % 2], EAST]
        south = [CORNER[1]]
        step = (.62, 1.05)[k % 2]
        while SOUTH - south[-1] - step > .55:
            south.append(south[-1] + step)
            step = rng.uniform(.8, 1.35)
        south.append(SOUTH)
        for a, b in zip(east, east[1:]):
            add([[a, 261 - r1], [b, 261 - r1], [b, 261 - r0], [a, 261 - r0]], KIND[k])
        for a, b in zip(south, south[1:]):
            add([[276 - r1, a], [276 - r0, a], [276 - r0, b], [276 - r1, b]], KIND[k])
    for e0, s0, e1 in APRON:
        add([[e0, s0], [e1, s0], [e1, 257.], [e0, 257.]], "floor")
    return out


FINISH = {"floor": ("Stone_Paver", (.24, .13, .06, 0)), "border": ("Stone_Step", (.38, .10, .10, 0)), "tread": ("Stone_Step", (.12, .46, .0, 0))}


def lay(m):
    """Lay the turn on the bed that is already there."""
    for k, (kind, quads) in enumerate(courses().items()):
        q = np.array(quads)[:, ::-1]  # flipped plan axes: reverse for an upward face
        v = np.stack([q[..., 0] - 225., 275. - q[..., 1], np.full(q.shape[:2], LEVEL)], 2)
        mat, color = FINISH[kind]
        st.slabs(m, v, .10, mat, (3, 3) if kind == "tread" else (2, 2), arris=(.006, .02), drop=(.010, .001), color=color, vary=.05, seed=259 + k,
                 rough=.004, broken=.05, wobble=.003)


def relay(m):
    """Take up the stones of the old mitre and lay the turn in their place. m is the finished layout of its tile."""
    if m.name != TILE:
        return
    v, c = np.vstack(m.v), np.vstack(m.c)
    size = np.fromiter(map(len, m.faces), int)
    ends = np.cumsum(size)
    ids = np.fromiter((i for f in m.faces for i in f), int)
    after = np.roll(ids, -1)
    after[ends - 1] = ids[ends - size]
    from scipy.sparse import coo_matrix  # here, because Blender reads this module for the stair check and has no scipy
    from scipy.sparse.csgraph import connected_components
    n, stone = connected_components(coo_matrix((np.ones(len(ids), np.int8), (ids, after)), shape=(len(v),) * 2), directed=False)
    centre = np.array([np.bincount(stone, v[:, k], minlength=n) for k in (0, 1)]).T / np.bincount(stone, minlength=n)[:, None]
    grit = m.slots.index("Gravel")
    old = region(centre[:, 0] + 225, 275 - centre[:, 1])
    old[stone[[f[0] for f, k in zip(m.faces, m.fmat) if k == grit]]] = False
    # A new survey or seed moves the joints. Then the turn would lie on, or stop short of, stones that stay.
    p = np.stack([v[:, 0] + 225, 275 - v[:, 1]], 1) + (centre[stone] * [1, -1] + [225, 275] - np.stack([v[:, 0] + 225, 275 - v[:, 1]], 1)) * .08
    stray = region(*p.T) != old[stone]
    stray &= (p[:, 0] > 272.05) & ~np.isin(stone, stone[[f[0] for f, k in zip(m.faces, m.fmat) if k == grit]])
    if stray.any():
        e, s = p[stray][0]
        raise ValueError(f"Paving joints moved at the gallery turn, first at E{e:.2f} S{s:.2f}. Fit turn.py to the new layout")
    keep = ~old[stone]
    left = np.flatnonzero(keep[ids[ends - size]])
    number = np.cumsum(keep) - 1
    m.v, m.c, m.count = [v[keep]], [c[keep]], int(keep.sum())
    m.faces = [tuple(number[list(m.faces[i])].tolist()) for i in left]
    m.fmat = [m.fmat[i] for i in left]
    m.fuv = [m.fuv[i] for i in left]
    lay(m)
