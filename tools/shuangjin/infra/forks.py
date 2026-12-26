"""The low walls where two ways part at different levels (survey/forks.py), and the paving sawn along them."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.infra import stone as st
from tools.shuangjin.survey import ground
from tools.shuangjin.survey.forks import HALF, cobbled, walls


def part(cells):
    """Saw the laid stones along each wall. Both pieces stay, so the joint is straight and nothing is left open beside it."""
    lines = [(w["line"], w["line"].min(0) - 1.6, w["line"].max(0) + 1.6) for w in walls(ground.load())]
    out = []
    for cell in cells:
        pieces, cut = [cell[0]], False
        c = cell[0].mean(0)
        for line, lo, hi in lines:
            if (c < lo).any() or (c > hi).any():
                continue
            for a, b in zip(line, line[1:]):
                size = float(np.linalg.norm(b - a))
                d = (b - a) / size
                n = np.array([d[1], -d[0]])
                left = []
                for q in pieces:
                    u, v = (q - a) @ d, (q - a) @ n
                    if u.max() < -.01 or u.min() > size + .01 or v.max() < -HALF or v.min() > HALF:
                        left.append(q)
                        continue
                    cut = True
                    band = st.clip(st.clip(q, n, float(n @ a) + HALF), -n, float(-n @ a) + HALF)
                    left += [st.clip(q, -n, float(-n @ a) - HALF), st.clip(q, n, float(n @ a) - HALF)]
                    if len(band) >= 3:
                        left += [st.clip(band, d, float(d @ a) - .01), st.clip(band, -d, float(-d @ b) - .01)]
                pieces = [q for q in left if len(q) >= 3 and worth(q)]
        out += [cell] if not cut else [(q, *cell[1:6], True) for q in pieces]
    return out


def worth(q):
    """Big enough to lay. A shard goes into the grit."""
    side = np.roll(q, -1, 0) - q
    size = np.linalg.norm(side, axis=1)
    keep = size > .012
    return keep.any() and abs(st.area(q)) > .02 and min(np.ptp(q @ [-d[1], d[0]]) for d in side[keep] / size[keep, None]) > .09


def rows():
    """The walls in the form of the other paved edges: face line, coping top, foot."""
    out = []
    for w in walls(ground.load()):
        d = np.gradient(w["line"], axis=0)
        n = np.stack([d[:, 1], -d[:, 0]], 1) / np.linalg.norm(d, axis=1)[:, None]
        out.append((w["name"], np.column_stack([w["line"] + n * .10, w["top"], w["foot"]]).round(3).tolist()))
    return out


def fill(m):
    """Grit in the joints along each wall, and under the cobbles of a closed corner down into the bank."""
    for w in walls(ground.load()):
        line = w["line"]
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        u = np.linspace(0, run[-1], max(2, math.ceil(run[-1] / .15)) + 1)
        at = np.stack([np.interp(u, run, line[:, k]) for k in (0, 1)], 1)
        g = np.gradient(at, axis=0)
        n = np.stack([g[:, 1], -g[:, 0]], 1) / np.linalg.norm(g, axis=1)[:, None]
        for side in (1, -1):
            off = np.linspace(HALF - .06, HALF + .70, 7)
            q = (at[:, None] + side * n[:, None] * off[None, :, None])
            e, s = q.reshape(-1, 2).T
            zone = ground.zone(e, s).reshape(q.shape[:2])
            z = ground.height(e, s).reshape(q.shape[:2]) - .06
            v = np.stack([q[..., 0] - 225, 275 - q[..., 1], z], -1)
            for i in range(len(u) - 1):
                for j in range(6):
                    k = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                    if not all(3 <= zone[t] <= 5 for t in k) and (off[j + 1] > .30 or not all(1 <= zone[t] <= 5 for t in k)):
                        continue
                    p = np.array([v[t] for t in k])
                    turn = (p[1] - p[0])[0] * (p[2] - p[0])[1] - (p[1] - p[0])[1] * (p[2] - p[0])[0]
                    p = p if turn > 0 else p[::-1]
                    m.add(p, [(0, 1, 2, 3)], "Gravel", color=(.52, .06, .24, 0), uvs=[p[:, :2]])
        if not len(w["bed"]):
            continue
        mid = w["bed"].mean(0)
        p = mid + (w["bed"] - mid) * 1.10                       # in under the coping and the upper kerb
        t = np.linspace(0, 1, 9)
        grid = np.array([p[0] + (p[1] - p[0]) * a + (p[2] - p[0]) * b for a in t for b in t if a + b <= 1 + 1e-9])
        from scipy.spatial import Delaunay
        tri = Delaunay(grid).simplices
        q = mid + (grid - mid) / 1.12                           # sample inside the bed
        z = cobbled(ground.load(), *q.T, ground.height(*q.T)) - .035
        v = np.column_stack([grid[:, 0] - 225, 275 - grid[:, 1], z])
        a, b, c_ = v[tri].transpose(1, 0, 2)
        turn = (b - a)[:, 0] * (c_ - a)[:, 1] - (b - a)[:, 1] * (c_ - a)[:, 0]
        tri = np.where(turn[:, None] < 0, tri[:, ::-1], tri)
        tri = tri[np.abs(turn) > 1e-9]
        m.add(v, tri.tolist(), "Gravel", color=(.58, .04, .29, 0), uvs=grid[tri])
