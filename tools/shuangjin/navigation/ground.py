"""Neighbourhoods on the measured floor. A grid column can hold several independent floors."""
from __future__ import annotations

import math

import numpy as np
from scipy import sparse
from scipy.sparse import csgraph

from .survey import PITCH, SIZE, WORK

STEP = 19.0  # 18 cm maximum rise plus the allowance for surface wear and sampling


class Ground:
    def __init__(self):
        samples = np.fromfile(WORK / "support.bin", dtype=[("column", "<i4"), ("z", "<f4")])
        self.columns = samples["column"].copy()
        self.xyz = np.column_stack(((self.columns % SIZE - SIZE // 2) * PITCH,
                                    (self.columns // SIZE - SIZE // 2) * PITCH, samples["z"]))
        self.head = np.full(SIZE * SIZE, -1, dtype=np.int32)
        self.below = np.full(len(samples), -1, dtype=np.int32)
        # The first sample in each column heads a short list of possible floors.
        rows = np.argsort(self.columns, kind="stable").astype(np.int32)
        again = self.columns[rows[1:]] == self.columns[rows[:-1]]
        self.below[rows[:-1][again]] = rows[1:][again]
        first = rows[np.r_[True, ~again]]
        self.head[self.columns[first]] = first
        self.open = np.ones(len(samples), bool)

    def find(self, columns, z, tolerance=STEP):
        result = self.head[columns]
        bad = np.flatnonzero((result >= 0) & (abs(self.xyz[result, 2] - z) > tolerance))
        while bad.size:
            result[bad] = self.below[result[bad]]
            bad = bad[(result[bad] >= 0) & (abs(self.xyz[result[bad], 2] - z[bad]) > tolerance)]
        return result

    def window(self, at, reach, height=75):
        x, y, z = at
        i, j = round(x / PITCH) + SIZE // 2, round(y / PITCH) + SIZE // 2
        cells = math.ceil(reach / PITCH)
        offsets = np.arange(-cells, cells + 1, dtype=np.int32)
        columns = (i + offsets + SIZE * (j + offsets[:, None])).ravel()
        rows = self.find(columns, np.full(len(columns), z), height)
        return rows[rows >= 0]

    def around(self, at, reach, height=75):
        rows = self.window(at, reach, height)
        return rows[np.linalg.norm(self.xyz[rows, :2] - at[:2], axis=1) <= reach]

    def neighbours(self, offsets=(1, SIZE)):
        """One-step neighbours on level ground, ramps and actual stair treads."""
        starts = np.arange(len(self.xyz), dtype=np.int32)
        for offset in offsets:
            end = self.find(self.columns + offset, self.xyz[:, 2])
            mask = (end != -1) & self.open & self.open[end]
            yield starts[mask], end[mask]

    def connect(self, portals=()):
        a, b = (np.concatenate(part) for part in zip(*self.neighbours()))
        # Follow the middle of a passage. One or two cells nearer the wall are still useful at a tight turn.
        degree = np.bincount(a, minlength=len(self.xyz)) + np.bincount(b, minlength=len(self.xyz))
        room = np.zeros(len(self.xyz), dtype=np.int8)
        inner = degree == 4
        for _ in range(6):
            room += inner
            keep = inner[a] & inner[b]
            inner[a[~keep]] = False
            inner[b[~keep]] = False
        self.clearance = room
        # Diagonals recover the walkable line through narrow, rotated passages. The editor checks
        # continuous body sweeps before accepting any run, including a single diagonal.
        c, d = (np.concatenate(part) for part in zip(*self.neighbours((SIZE - 1, SIZE + 1))))
        count = len(a)
        a, b = np.r_[a, c], np.r_[b, d]
        del c, d
        cost = 10 + (6 - np.minimum(room[a], room[b])) ** 2
        cost[count:] += 4
        if portals:
            i, j = np.array(list(portals), dtype=np.int32).T
            a, b = np.r_[a, i], np.r_[b, j]
            span = np.linalg.norm(self.xyz[i] - self.xyz[j], axis=1)
            cost = np.r_[cost, 80 + np.round(span * 10 / PITCH)]
        one_way = sparse.csr_matrix((cost.astype(np.float32), (a, b)), shape=(len(room), len(room)))
        graph = one_way + one_way.T
        _, group = csgraph.connected_components(graph, directed=True, connection="strong")
        self.reached = group == np.bincount(group).argmax()
        return graph, group
