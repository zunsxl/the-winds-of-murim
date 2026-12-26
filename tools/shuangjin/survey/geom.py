"""Plan geometry in metres (e, s). numpy only, so it also runs inside Blender."""
from __future__ import annotations

import math

import numpy as np


def flatten_path(d: str, step: float = 2.0) -> np.ndarray:
    """SVG path (M L H V Q T Z, absolute) to one closed or open polyline. Curves are sampled about every `step` m."""
    import re
    tok = re.findall(r"[MLHVQTZ]|-?\d+(?:\.\d+)?", d)
    pts: list[tuple[float, float]] = []
    i, cmd, ctrl = 0, "", None
    cur = (0.0, 0.0)
    while i < len(tok):
        if tok[i].isalpha():
            cmd = tok[i]
            i += 1
            if cmd == "Z":
                continue
        if cmd in "ML":
            cur = (float(tok[i]), float(tok[i + 1]))
            i += 2
            pts.append(cur)
            ctrl = None
            if cmd == "M":
                cmd = "L"
        elif cmd == "H":
            cur = (float(tok[i]), cur[1])
            i += 1
            pts.append(cur)
            ctrl = None
        elif cmd == "V":
            cur = (cur[0], float(tok[i]))
            i += 1
            pts.append(cur)
            ctrl = None
        elif cmd in "QT":
            if cmd == "Q":
                ctrl = (float(tok[i]), float(tok[i + 1]))
                i += 2
            else:
                ctrl = cur if ctrl is None else (2 * cur[0] - ctrl[0], 2 * cur[1] - ctrl[1])
            end = (float(tok[i]), float(tok[i + 1]))
            i += 2
            n = max(4, int(math.ceil((math.dist(cur, ctrl) + math.dist(ctrl, end)) / step)))
            for k in range(1, n + 1):
                t = k / n
                pts.append(tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for a, b, c in zip(cur, ctrl, end)))
            cur = end
    return np.array(pts, float)


def area(poly) -> float:
    p = np.asarray(poly, float)
    x, y = p[:, 0], p[:, 1]
    return float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) / 2)


def inside(poly, e, s) -> np.ndarray:
    """Even-odd test. e and s are equal-shaped arrays."""
    p = np.asarray(poly, float)
    e, s = np.asarray(e, float), np.asarray(s, float)
    if e.ndim == 0:
        return inside(poly, e[None], s[None])[0]
    out = np.zeros(e.shape, bool)
    lo, hi = p.min(0), p.max(0)
    box = (e >= lo[0]) & (e <= hi[0]) & (s >= lo[1]) & (s <= hi[1])
    if not box.any():
        return out
    x, y = e[box], s[box]
    q = np.roll(p, -1, axis=0)
    if x.size <= 32:
        dy = q[:, 1] - p[:, 1]
        dy = np.where(dy == 0, 1.0, dy)
        up = (p[:, 1] > y[:, None]) != (q[:, 1] > y[:, None])
        out[box] = np.sum(up & (x[:, None] < (q[:, 0] - p[:, 0]) * (y[:, None] - p[:, 1]) / dy + p[:, 0]), axis=1) % 2 == 1
        return out
    hit = np.zeros(x.shape, bool)
    for (x0, y0), (x1, y1) in zip(p, q):
        if y0 == y1:
            continue
        hit ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    out[box] = hit
    return out


def seg_dist(a, b, e, s) -> tuple[np.ndarray, np.ndarray]:
    """Distance to segment ab and the clamped parameter along it."""
    ax, ay = a[0], a[1]
    dx, dy = b[0] - ax, b[1] - ay
    l2 = dx * dx + dy * dy
    t = np.zeros(np.shape(e)) if l2 == 0 else np.clip(((e - ax) * dx + (s - ay) * dy) / l2, 0, 1)
    return np.hypot(e - ax - t * dx, s - ay - t * dy), t


def line_dist(line, e, s, closed: bool = False) -> np.ndarray:
    p = np.asarray(line, float)
    best = np.full(np.shape(e), np.inf)
    n = len(p)
    for i in range(n if closed else n - 1):
        best = np.minimum(best, seg_dist(p[i], p[(i + 1) % n], e, s)[0])
    return best


def rect(e: float, s: float, w: float, d: float, yaw: float, grow=(0, 0, 0, 0)) -> np.ndarray:
    """Corners NW, NE, SE, SW of a clockwise-rotated rectangle grown by (N, S, E, W) metres on its local sides."""
    n, so, ea, we = grow
    r = math.radians(yaw)
    c, k = math.cos(r), math.sin(r)
    loc = [(-w / 2 - we, -d / 2 - n), (w / 2 + ea, -d / 2 - n), (w / 2 + ea, d / 2 + so), (-w / 2 - we, d / 2 + so)]
    return np.array([(e + x * c - y * k, s + x * k + y * c) for x, y in loc])


def lot_rect(lot: dict, grow=(0, 0, 0, 0)) -> np.ndarray:
    return rect(lot["e"], lot["s"], lot["w"], lot["d"], lot["yaw"], grow)


def lot_local(lot: dict, e, s) -> tuple[np.ndarray, np.ndarray]:
    r = math.radians(lot["yaw"])
    c, k = math.cos(r), math.sin(r)
    de, ds = np.asarray(e, float) - lot["e"], np.asarray(s, float) - lot["s"]
    return de * c + ds * k, -de * k + ds * c


def side_vec(side: str) -> tuple[int, int]:
    return {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[side]


def door_point(lot: dict) -> tuple[float, float]:
    x, y = side_vec(lot["door"])
    r = math.radians(lot["yaw"])
    u, v = x * lot["w"] / 2, y * lot["d"] / 2
    return lot["e"] + u * math.cos(r) - v * math.sin(r), lot["s"] + u * math.sin(r) + v * math.cos(r)


def convex_overlap(a, b, slack: float = 0.0) -> bool:
    """Separating axis test for convex polygons. True when they overlap by more than slack."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    for p in (a, b):
        d = np.roll(p, -1, axis=0) - p
        for nx, ny in np.stack([-d[:, 1], d[:, 0]], 1):
            ln = math.hypot(nx, ny)
            if ln < 1e-9:
                continue
            pa, pb = (a @ [nx, ny]) / ln, (b @ [nx, ny]) / ln
            if pa.max() <= pb.min() + slack or pb.max() <= pa.min() + slack:
                return False
    return True


def seg_hits(p0, p1, q0, q1):
    """Proper or touching intersection parameter pair (t, u), or None."""
    d, f = np.subtract(p1, p0), np.subtract(q1, q0)
    den = d[0] * f[1] - d[1] * f[0]
    if abs(den) < 1e-12:
        return None
    g = np.subtract(q0, p0)
    t, u = (g[0] * f[1] - g[1] * f[0]) / den, (g[0] * d[1] - g[1] * d[0]) / den
    return (t, u) if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9 else None


def resample(line, step: float) -> np.ndarray:
    """Points about every `step` metres, keeping the original vertices. Extra columns are interpolated."""
    p = np.asarray(line, float)
    out = [p[0]]
    for a, b in zip(p, p[1:]):
        n = max(1, int(math.ceil(math.dist(a[:2], b[:2]) / step)))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return np.array(out)


def simplify(line, tol: float) -> np.ndarray:
    """Douglas-Peucker on all columns."""
    p = np.asarray(line, float)
    if len(p) < 3:
        return p
    keep, stack = np.zeros(len(p), bool), [(0, len(p) - 1)]
    keep[[0, -1]] = True
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = p[i], p[j]
        d = b - a
        l2 = float(d @ d)
        q = p[i + 1:j] - a
        t = np.clip(q @ d / l2, 0, 1) if l2 > 0 else np.zeros(len(q))
        r = np.linalg.norm(q - np.outer(t, d), axis=1)
        k = int(r.argmax())
        if r[k] > tol:
            k += i + 1
            keep[k] = True
            stack += [(i, k), (k, j)]
    return p[keep]
