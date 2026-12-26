"""Stone laid by hand. Vectorised block builder plus the coursing layouts used by bridges, banks, walls and paving.

Everything here works in the Blender city frame (x east, y north, z up, metres) and writes straight into a meshkit Mesh.
One call to `blocks` lays any number of stones that share an outline resolution. Each stone gets a sunk skirt, a
rounded arris, a slightly uneven dressed face, its own UV offset and painted wear, so nothing repeats.
"""
from __future__ import annotations

import math

import numpy as np

UP = np.array([0.0, 0.0, 1.0])


# -- noise --------------------------------------------------------------------------------------------------------
def _hash(i, j, k, seed):
    n = (i * 374761393 + j * 668265263 + k * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 32767.5 - 1.0


def noise(p, freq=1.0, seed=0):
    """Smooth value noise in [-1, 1] for points (..., 3) or (..., 2)."""
    p = np.asarray(p, float) * freq
    if p.shape[-1] == 2:
        p = np.concatenate([p, np.zeros(p.shape[:-1] + (1,))], -1)
    f = np.floor(p)
    i = f.astype(np.int64)
    t = p - f
    t = t * t * (3 - 2 * t)
    out = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (t[..., 0] if a else 1 - t[..., 0]) * (t[..., 1] if b else 1 - t[..., 1]) * (t[..., 2] if c else 1 - t[..., 2])
                out = out + w * _hash(i[..., 0] + a, i[..., 1] + b, i[..., 2] + c, seed)
    return out


def fbm(p, freq=1.0, seed=0, octaves=3):
    total, amp = 0.0, 1.0
    for o in range(octaves):
        total = total + amp * noise(p, freq * 2 ** o, seed + o * 17)
        amp *= 0.5
    return total / 1.75


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# -- outlines -----------------------------------------------------------------------------------------------------
def chipped(corners, rng: np.random.Generator, chip=(0.006, 0.022), broken=0.08, big=(0.03, 0.09), wobble=0.006, sides=1):
    """Turn (K, 4, 3) corners into (K, 4 * (2 + sides), 3) hand-cut outlines. Points only ever move inward."""
    q = np.asarray(corners, float)
    k = len(q)
    c = rng.uniform(*chip, (k, 4))
    c = np.where(rng.random((k, 4)) < broken, rng.uniform(*big, (k, 4)), c)
    nxt = np.roll(q, -1, 1)
    d = nxt - q
    ln = np.maximum(np.linalg.norm(d, axis=2), 1e-6)
    c1 = np.minimum(c, ln * 0.3)
    c2 = np.minimum(np.roll(c, -1, 1), ln * 0.3)
    centre = q.mean(1, keepdims=True)
    pts = []
    for s in range(sides + 2):
        t = c1 / ln if s == 0 else (1 - c2 / ln if s == sides + 1 else np.clip(s / (sides + 1) + rng.uniform(-.09, .09, (k, 4)), 0, 1))
        p = q + d * t[..., None]
        if 0 < s <= sides and wobble:
            inward = centre - p
            inward /= np.maximum(np.linalg.norm(inward, axis=2, keepdims=True), 1e-6)
            p = p + inward * (rng.random((k, 4)) * wobble * np.minimum(1, ln / 0.4))[..., None]
        pts.append(p)
    return np.stack(pts, 2).reshape(k, -1, 3)


def resample(poly, n):
    """Arc-length resample a closed polygon (m, 3) to n points."""
    p = np.asarray(poly, float)
    q = np.vstack([p, p[:1]])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    t = np.linspace(0, run[-1], n, endpoint=False)
    return np.stack([np.interp(t, run, q[:, a]) for a in range(q.shape[1])], 1)


def soften(outlines, amount=0.5):
    """Round the corners of river-worn or roughly dressed stones."""
    p = np.asarray(outlines, float)
    return p * (1 - amount) + 0.5 * amount * (np.roll(p, 1, 1) + np.roll(p, -1, 1))


# -- the stone ----------------------------------------------------------------------------------------------------
ROUNDED = ((0.0, 0.026), (0.006, 0.0085), (0.020, 0.001))
CRISP = ((0.0, 0.016), (0.012, 0.001))
BOULDER = ((0.0, 0.055), (0.018, 0.022), (0.055, 0.004))


def _inset(out, nrm, dist):
    e = np.roll(out, -1, 1) - out
    e = e / np.maximum(np.linalg.norm(e, axis=2, keepdims=True), 1e-9)
    inward = np.cross(nrm[:, None, :], e)
    prev = np.roll(inward, 1, 1)
    d = (inward + prev) / np.maximum(1 + (inward * prev).sum(2, keepdims=True), 0.55)
    return out + d * dist[:, None, None]


def blocks(mesh, outlines, normals=None, depth=0.12, mat="Stone_Ashlar", profile=ROUNDED, dome=0.004, rough=0.003,
           rough_freq=5.0, color=(0.12, 0.05, 0.05, 0.0), vary=0.06, edge_wear=0.18, joint_moss=0.25, joint_grime=0.2,
           along=None, face=None, seed=1, deform=None, scale_profile=1.0, inner=0.45, core=True) -> tuple[int, int]:
    """Lay K stones. outlines (K, n, 3) counter-clockwise seen from the exposed side. Returns the new vertex span.

    face: optional callable (points (m, 3), weight (m,)) -> offset along the normal, for tooling, dishing or relief.
    deform: optional callable (points) -> points, run last.
    """
    out = np.asarray(outlines, float)
    if out.ndim == 2:
        out = out[None]
    k, n = out.shape[:2]
    if k == 0:
        return (mesh.count, mesh.count)
    rng = np.random.default_rng(abs(hash((seed, k, n))) % (2 ** 32) if not isinstance(seed, int) else seed * 7919 + k * 31 + n)
    if normals is None:
        a, b = out - out.mean(1, keepdims=True), np.roll(out, -1, 1) - out.mean(1, keepdims=True)
        nrm = np.cross(a, b).sum(1)
    else:
        nrm = np.broadcast_to(np.asarray(normals, float), (k, 3)).copy()
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    dep = np.broadcast_to(np.asarray(depth, float), (k,))
    ctr = out.mean(1)
    edge = np.roll(out, -1, 1) - out
    el = np.maximum(np.linalg.norm(edge, axis=2), 1e-9)
    inw = np.cross(nrm[:, None, :], edge / el[..., None])
    inrad = np.maximum(((ctr[:, None, :] - out) * inw).sum(2).min(1), 0.004)
    lim = np.minimum(1.0, inrad * 0.55 / (profile[-1][0] * scale_profile + 1e-9)) * scale_profile
    N = nrm[:, None, :]
    rings = [out - N * dep[:, None, None]]
    for ins, drop in profile:
        rings.append(_inset(out, nrm, ins * lim) - N * (drop * lim)[:, None, None])
    mid = out + (ctr[:, None, :] - out) * inner
    lift = dome * np.minimum(1, inrad / 0.2)
    if core:  # an extra ring keeps large faces from creasing toward the centre
        rings.append(mid + N * lift[:, None, None])
    centre = ctr + nrm * (lift * 1.15)[:, None]
    m = len(rings)
    v = np.concatenate([np.stack(rings, 1).reshape(k, m * n, 3), centre[:, None, :]], 1)
    w = np.concatenate([np.repeat(np.array([0, .25] + [.8] * (len(profile) - 1) + [1.0] * core), n), [1.0]])
    off = rough * fbm(v, rough_freq, seed) * w
    if face is not None:
        off = off + face(v.reshape(-1, 3), np.tile(w, k)).reshape(k, -1)
    v = v + nrm[:, None, :] * off[..., None]
    # colour
    col = np.broadcast_to(np.asarray(color, float), (k, 4)).copy()
    col[:, :3] += rng.normal(0, vary, (k, 3)) * (1, .7, .4)
    c = np.repeat(col[:, None, :], m * n + 1, 1)
    ring_id = np.concatenate([np.repeat(np.arange(m), n), [m]])
    c[:, ring_id <= 1, 0] += joint_grime
    c[:, ring_id <= 1, 2] += joint_moss
    wear = np.isin(ring_id, range(2, m - 1 if core else m))
    c[:, wear, 1] += edge_wear * (0.6 + 0.8 * rng.random((k, int(wear.sum()))))
    # uv frame, V along the longest direction
    if along is None:
        q = out - ctr[:, None, :]
        ax = np.linalg.eigh(np.einsum("kni,knj->kij", q, q))[1][:, :, 2]
    else:
        ax = np.broadcast_to(np.asarray(along, float), (k, 3)).copy()
    ax = ax - nrm * (ax * nrm).sum(1, keepdims=True)
    ax /= np.maximum(np.linalg.norm(ax, axis=1, keepdims=True), 1e-9)
    across = np.cross(ax, nrm)
    o = rng.random((k, 1, 2)) * 9
    rel = v - ctr[:, None, :]
    uv = np.stack([np.einsum("kvi,ki->kv", rel, across), np.einsum("kvi,ki->kv", rel, ax)], 2) + o
    per = np.concatenate([np.zeros((k, 1)), np.cumsum(el, 1)], 1)
    # faces
    i = np.arange(n)
    j = (i + 1) % n
    quads = np.concatenate([np.stack([r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i], 1) for r in range(m - 1)])
    tris = np.stack([(m - 1) * n + i, (m - 1) * n + j, np.full(n, m * n)], 1)
    base = mesh.count + np.arange(k)[:, None, None] * (m * n + 1)
    fq, ft = (quads[None] + base).reshape(-1, 4), (tris[None] + base).reshape(-1, 3)
    uq = uv[:, quads]  # (k, fq, 4, 2)
    su = np.stack([np.stack([per[:, i], np.zeros((k, n))], 2), np.stack([per[:, i + 1], np.zeros((k, n))], 2),
                   np.stack([per[:, i + 1], np.broadcast_to(dep[:, None], (k, n))], 2),
                   np.stack([per[:, i], np.broadcast_to(dep[:, None], (k, n))], 2)], 2)
    uq[:, :n] = su + o[:, None]
    slot = mesh.slot(mat)
    vv = v.reshape(-1, 3)
    if deform is not None:
        vv = deform(vv)
    start = mesh.count
    mesh.v.append(vv)
    mesh.c.append(np.clip(c.reshape(-1, 4), 0, 1))
    mesh.faces += list(map(tuple, fq.tolist())) + list(map(tuple, ft.tolist()))
    mesh.fuv += list(uq.reshape(-1, 4, 2)) + list(uv[:, tris].reshape(-1, 3, 2))
    mesh.fmat += [slot] * (len(fq) + len(ft))
    mesh.count += len(vv)
    return (start, mesh.count)


def tint(mesh, start, fn):
    """fn(points, colours) -> colours over everything added since vertex `start`."""
    pos = 0
    for a, (v, c) in enumerate(zip(mesh.v, mesh.c)):
        if pos >= start:
            mesh.c[a] = np.clip(fn(v, c), 0, 1)
        pos += len(v)


# -- coursing -----------------------------------------------------------------------------------------------------
def course_lines(z0, z1, rng, lo=0.26, hi=0.42):
    z = [z0]
    while z[-1] < z1 - lo * 0.6:
        z.append(z[-1] + rng.uniform(lo, hi))
    return z


def coursed(length, foot, top, rng, height=(0.26, 0.42), width=(0.45, 1.15), joint=0.012, split=0.07, z0=None, inside=None):
    """Cells (K, 4, 2) of (run, z) for a coursed wall. foot and top are callables of run. Level beds, broken joints."""
    lo = min(float(foot(u)) for u in np.linspace(0, length, 40))
    hi = max(float(top(u)) for u in np.linspace(0, length, 40))
    lines = course_lines(lo if z0 is None else z0, hi, rng, *height)
    cells, prev = [], []
    g = joint / 2
    for a, b in zip(lines, lines[1:] + [lines[-1] + height[0]]):
        u, cuts = -rng.uniform(0, width[0]), []
        while u < length:
            nxt = u + rng.uniform(*width) * (0.8 + (b - a))
            if any(abs(nxt - p) < 0.12 for p in prev):
                nxt += 0.16
            if length - nxt < width[0] * 0.45:
                nxt = length
            u0, u1 = max(u, 0), min(nxt, length)
            if u1 - u0 > 0.06:
                rows = [(a, b)]
                if rng.random() < split:
                    m = a + (b - a) * rng.uniform(.42, .58)
                    rows = [(a, m), (m, b)]
                for p, q in rows:
                    u0, u1 = max(u, 0), min(nxt, length)
                    gap = lambda x: min(q, float(top(x))) - max(p, float(foot(x))) - .03  # noqa: E731,B023
                    if gap(u0) < 0 or gap(u1) < 0:  # a raking head or foot cuts this course: end the stone where the line leaves it
                        s = np.linspace(u0, u1, 9)
                        ok = [x for x in s if gap(x) >= 0]
                        if not ok:
                            continue
                        u0, u1 = ok[0], ok[-1]
                        if u1 - u0 < .07:
                            continue
                    t0, t1 = min(q, float(top(u0))), min(q, float(top(u1)))
                    b0, b1 = max(p, float(foot(u0))), max(p, float(foot(u1)))
                    if max(t0 - b0, t1 - b1) < 0.05:
                        continue
                    if inside is not None and not inside((u0 + u1) / 2, (b0 + b1 + t0 + t1) / 4):
                        continue
                    jo = rng.uniform(-.003, .003)
                    cells.append([(u0 + g, b0 + g + jo), (u1 - g, b1 + g + jo), (u1 - g, t1 - g), (u0 + g, t0 - g)])
            cuts.append(nxt)
            u = nxt
        prev = cuts
    return np.array(cells, float).reshape(-1, 4, 2)


def voronoi_cells(width, height, size, rng, aspect=1.5, jitter=0.36, merge=0.0):
    """Interlocking uneven stones over a (run, z) or (x, y) rectangle. Returns a list of polygons in 2D."""
    sx, sy = size * math.sqrt(aspect), size / math.sqrt(aspect)
    nx, ny = max(1, round(width / sx)), max(1, round(height / sy))
    gx, gy = np.meshgrid(np.arange(-2, nx + 2), np.arange(-2, ny + 2))
    seeds = np.stack([(gx + .5 + (gy % 2) * .5 + rng.uniform(-jitter, jitter, gx.shape)) * width / nx,
                      (gy + .5 + rng.uniform(-jitter, jitter, gx.shape)) * height / ny], 2)
    rows, cols = gx.shape
    gone = rng.random(gx.shape) < merge  # a missing seed lets its neighbours grow into one another's place
    polys = []
    for r in range(1, rows - 1):
        for c in range(1, cols - 1):
            p = seeds[r, c]
            if gone[r, c] or not (-sx < p[0] < width + sx and -sy < p[1] < height + sy):
                continue
            R = 1.7 * max(sx, sy)
            poly = np.array([[max(0, p[0] - R), max(0, p[1] - R)], [min(width, p[0] + R), max(0, p[1] - R)],
                             [min(width, p[0] + R), min(height, p[1] + R)], [max(0, p[0] - R), min(height, p[1] + R)]], float)
            near = seeds[max(0, r - 2):r + 3, max(0, c - 2):c + 3][~gone[max(0, r - 2):r + 3, max(0, c - 2):c + 3]]
            dist = np.hypot(*(near - p).T)
            order = np.argsort(dist)[1:]
            for k in order:
                if dist[k] / 2 > np.hypot(*(poly - p).T).max():
                    break
                nrm = (near[k] - p) / dist[k]
                poly = clip(poly, nrm, float(nrm @ (p + near[k]) / 2))
                if len(poly) < 3:
                    break
            if len(poly) >= 3 and area(poly) > 0.006:
                polys.append(poly)
    return polys


def clip(poly, nrm, d):
    """Keep the part of a 2D polygon with nrm.x <= d."""
    s = poly @ np.asarray(nrm)[:2] - d if poly.shape[1] == 2 else poly[:, :2] @ np.asarray(nrm)[:2] - d
    if (s <= 1e-9).all():
        return poly
    if (s >= -1e-9).all():
        return poly[:0]
    out = []
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        if s[i] <= 0:
            out.append(poly[i])
        if (s[i] < 0) != (s[j] < 0) and s[i] != s[j]:
            t = s[i] / (s[i] - s[j])
            if 0 < t < 1:
                out.append(poly[i] + (poly[j] - poly[i]) * t)
    return np.array(out) if out else poly[:0]


def area(poly):
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def shrink(poly, d):
    """Inset a convex 2D polygon by d with half-plane clips, keeping joints an even width."""
    out = poly
    n = len(poly)
    for i in range(n):
        e = poly[(i + 1) % n] - poly[i]
        ln = np.linalg.norm(e)
        if ln < 1e-6:
            continue
        nr = np.array([e[1], -e[0]]) / ln
        out = clip(out, nr, float(nr @ poly[i]) - d)
        if len(out) < 3:
            return out[:0]
    return out


# -- large flat stones that need an even surface: treads, flagstones, copings ------------------------------------------
def slabs(mesh, quads, depth=0.12, mat="Stone_Paver", grid=(3, 3), arris=(0.007, 0.022), drop=(0.011, 0.0015), chip=(0.0, 0.012),
          broken=0.1, big=(0.02, 0.06), wobble=0.007, rough=0.0035, rough_freq=3.0, dome=0.0, color=(0.14, 0.1, 0.05, 0), vary=0.07,
          edge_wear=0.2, joint_moss=0.35, joint_grime=0.25, seed=1, face=None, deform=None, closed=False):
    """K quads (K, 4, 3), counter-clockwise seen from the exposed side, as gridded slabs. Clean under dishing and glancing light."""
    q = np.asarray(quads, float)
    k = len(q)
    if k == 0:
        return (mesh.count, mesh.count)
    rng = np.random.default_rng(seed * 104729 + k)
    lu = np.linalg.norm(q[:, 1] - q[:, 0], axis=1)
    lv = np.linalg.norm(q[:, 3] - q[:, 0], axis=1)
    nrm = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)

    def ticks(length, inner):
        a = np.minimum(np.array(arris)[None], length[:, None] * np.array([.08, .2])[None, :len(arris)])
        t = np.concatenate([np.zeros((k, 1)), a / length[:, None]], 1)
        mid = np.linspace(0, 1, inner + 2)[1:-1]
        lo, hi = t[:, -1:], 1 - t[:, -1:]
        return np.concatenate([t, lo + (hi - lo) * mid[None], 1 - t[:, ::-1]], 1)

    tu, tv = ticks(lu, grid[0]), ticks(lv, grid[1])
    nu, nv = tu.shape[1], tv.shape[1]
    U = np.repeat(tu[:, None, :], nv, 1).reshape(k, -1)
    V = np.repeat(tv[:, :, None], nu, 2).reshape(k, -1)
    # distance to the edge in metres and to each corner
    du, dv = np.minimum(U, 1 - U) * lu[:, None], np.minimum(V, 1 - V) * lv[:, None]
    ed = np.minimum(du, dv)
    c = rng.uniform(*chip, (k, 4))
    c = np.where(rng.random((k, 4)) < broken, rng.uniform(*big, (k, 4)), c)
    c = np.minimum(c, np.minimum(lu, lv)[:, None] * .3)
    which = (V > .5) * 2 + ((U > .5) ^ (V > .5)) * 1
    cut = np.take_along_axis(c, which.astype(int), 1)
    short = np.maximum(cut - (du + dv), 0)  # how far inside a clipped corner this vertex sits
    p = ((1 - U) * (1 - V))[..., None] * q[:, None, 0] + (U * (1 - V))[..., None] * q[:, None, 1] + (U * V)[..., None] * q[:, None, 2] + ((1 - U) * V)[..., None] * q[:, None, 3]
    ctr = q.mean(1)[:, None, :]
    toward = ctr - p
    toward /= np.maximum(np.linalg.norm(toward, axis=2, keepdims=True), 1e-9)
    p = p + toward * (short * .72)[..., None]
    rim = np.exp(-ed / .012)
    p = p + toward * (rim * wobble * (.5 + .5 * noise(p, 5.0, seed)))[..., None]
    fall = ([0, arris[0], 9], [drop[0], 0, 0]) if len(arris) == 1 else ([0, arris[0], arris[1], 9], [drop[0], drop[1] + drop[0] * .15, 0, 0])
    h = -np.interp(ed.ravel(), *fall).reshape(k, -1)
    h = h - np.minimum(short, .05) * .25
    h = h + rough * fbm(p + ctr * .37, rough_freq, seed) * np.clip(ed / .03, .25, 1) + dome * np.clip(ed / .2, 0, 1)
    if face is not None:
        h = h + face(p.reshape(-1, 3)).reshape(k, -1)
    N = nrm[:, None, :]
    p = p + N * h[..., None]
    # skirt
    idx = np.arange(nu * nv).reshape(nv, nu)
    loop = np.concatenate([idx[0, :-1], idx[:-1, -1], idx[-1, ::-1][:-1], idx[::-1, 0][:-1]])
    m = len(loop)
    dep = np.broadcast_to(np.asarray(depth, float), (k,))
    sk = p[:, loop] - N * dep[:, None, None]
    v = np.concatenate([p, sk], 1)
    n = v.shape[1]
    col = np.broadcast_to(np.asarray(color, float), (k, 4)).copy()
    col[:, :3] += rng.normal(0, vary, (k, 3)) * (1, .7, .4)
    cc = np.repeat(col[:, None, :], n, 1)
    r = np.concatenate([rim, np.ones((k, m))], 1)
    cc[..., 0] += joint_grime * r
    cc[..., 2] += joint_moss * r * (.6 + .6 * noise(v, .8, seed + 3))
    cc[:, :nu * nv, 1] += edge_wear * np.exp(-((ed - arris[-1] * .7) / .014) ** 2)
    a, b, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel()
    e = idx[1:, :-1].ravel()
    top = np.stack([a, b, d, e], 1)
    i = np.arange(m)
    j = (i + 1) % m
    side = np.stack([nu * nv + i, nu * nv + j, loop[j], loop[i]], 1)
    swap = lu > lv  # V along the longer side
    uv = np.stack([np.where(swap[:, None], V * lv[:, None], U * lu[:, None]), np.where(swap[:, None], -U * lu[:, None], V * lv[:, None])], 2)
    o = rng.random((k, 1, 2)) * 9
    uv = uv + o
    per = np.concatenate([[0], np.cumsum(np.ones(m))])[None] * ((lu + lv) * 2 / m)[:, None]
    z0, zd = np.zeros((k, m)), np.broadcast_to(dep[:, None], (k, m))
    suv = np.stack([np.stack([per[:, i], z0], 2), np.stack([per[:, i + 1], z0], 2), np.stack([per[:, i + 1], zd], 2), np.stack([per[:, i], zd], 2)], 2) + o[:, None]
    base = mesh.count + np.arange(k)[:, None, None] * n
    fa = np.concatenate([(top[None] + base).reshape(-1, 4), (side[None] + base).reshape(-1, 4)])
    vv = v.reshape(-1, 3)
    if deform is not None:
        vv = deform(vv)
    start = mesh.count
    mesh.v.append(vv)
    mesh.c.append(np.clip(cc.reshape(-1, 4), 0, 1))
    mesh.faces += list(map(tuple, fa.tolist()))
    mesh.fuv += list(uv[:, top].reshape(-1, 4, 2)) + list(suv.reshape(-1, 4, 2))
    mesh.fmat += [mesh.slot(mat)] * len(fa)
    if closed:  # an underside, for anything that overhangs: the engine draws one side of a face only
        under = nu * nv + np.arange(m)[::-1]
        mesh.faces += [tuple(int(t) for t in under + mesh.count + k_ * n) for k_ in range(k)]
        mesh.fuv += list(uv[:, loop[::-1]])
        mesh.fmat += [mesh.slot(mat)] * k
    mesh.count += len(vv)
    return (start, mesh.count)
