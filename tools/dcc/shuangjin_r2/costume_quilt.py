"""Hand-sewn quilting: uneven channels along the warp, pulled in by rows of running stitches.

The channels are real relief. A groove is a line of points in the mesh, so the
padding also shows at the edge of the figure. The settings of a quilted piece are
gap (mean width of a channel), depth, thread, pitch (one stitch and its gap),
flat (worn places) and seed.
"""
import numpy as np

import garment as g

PLAIN = dict(gap=.027, depth=.0050, thread='6A5038', pitch=.0115, flat=(), seed=5)


def lines(low, high, gap, seed, inset=.0):
    """Uneven places of the grooves between two edges."""
    rng = np.random.default_rng(seed)
    count = max(int(round((high - low) / gap)), 1)
    step = 1. + rng.uniform(-.24, .24, count)
    at = low + np.cumsum(step)[:-1] / step.sum() * (high - low)
    return at[(at > low + inset) & (at < high - inset)]


def wander(u, v, seed):
    """The sewing line drifts a little from the thread of the cloth."""
    q = np.stack((u, v), axis=-1)
    return u + .0035 * g.noise(q, .13, seed) + .0012 * g.noise(q, .035, seed + 1)


def loft(u, at):
    """Height of the padding: 0 in a groove, 1 in the middle of a channel. Also the width of the channel."""
    k = np.clip(np.searchsorted(at, u), 1, len(at) - 1)
    wide = at[k] - at[k - 1]
    return np.sin(np.pi * np.clip((u - at[k - 1]) / wide, 0., 1.)) ** 1.35, wide


def worn(w, p, flat):
    """How much padding is left: 1 where it is new, less at the worn places [way point, radius, loss]."""
    left = np.ones(len(p))
    for spot, radius, loss in flat:
        far = np.linalg.norm(p - w.spot(spot), axis=1)
        left *= 1. - loss * g.step(radius, radius * .35, far)
    return left


def cut(v, tri, uv, label, rules):
    """Split a mesh along its sewing lines.

    uv is metres per corner and label the panel of each triangle. Returns the
    points as mixes (a, b, t) of old ones, the triangles, their corners in uv, the
    height of the padding per point, and the pairs of points along each groove.
    """
    u = wander(uv[..., 0], uv[..., 1], rules['seed'])
    grooves = {}
    for k in np.unique(label):
        own = u[label == k]
        at = lines(own.min(), own.max(), rules['gap'], rules['seed'] + int(k))
        grooves[k] = np.r_[own.min() - rules['gap'], at, own.max() + rules['gap']]
        # A point close to a line is taken as lying on it.
        near = at[np.abs(own[..., None] - at).argmin(axis=-1)] if len(at) else own + 1.
        u[label == k] = np.where(abs(own - near) < .0036, near, own)
    mix = [(k, k, 0.) for k in range(len(v))]
    on = {}

    def point(a, b, t):
        if a > b:
            a, b, t = b, a, 1. - t
        row = on.setdefault((a, b), {})
        for s, k in row.items():
            if abs(s - t) < 2e-3:
                return k
        mix.append((a, b, t))
        row[t] = len(mix) - 1
        return row[t]

    corners = [(0, 1), (1, 2), (2, 0)]
    for f, x, k in zip(tri, u, label):
        at = grooves[k]
        for i, j in corners:
            low, high = sorted((x[i], x[j]))
            for c in at[(at > low + 1e-7) & (at < high - 1e-7)]:
                point(int(f[i]), int(f[j]), (c - x[i]) / (x[j] - x[i]))
    faces, flat, height, pairs = [], [], np.ones(len(mix)), {}
    for f, x, q, k in zip(tri, u, uv, label):
        loop = []
        for i, j in corners:
            a, b = int(f[i]), int(f[j])
            loop.append((a, x[i], *q[i]))
            row = on.get((min(a, b), max(a, b)), {})
            for t, n in sorted((t if a < b else 1. - t, n) for t, n in row.items()):
                loop.append((n, x[i] + (x[j] - x[i]) * t, *(q[i] + (q[j] - q[i]) * t)))
        at = grooves[k]
        rise, wide = loft(np.array([p[1] for p in loop]), at)
        for p, h, c in zip(loop, rise * np.clip(wide / rules['gap'], .6, 1.2), wide):
            height[p[0]] = min(height[p[0]], h)
        inside = at[(at > min(x) + 1e-7) & (at < max(x) - 1e-7)]
        for c in [*inside, None]:
            part = loop if c is None else [p for p in loop if p[1] <= c + 1e-6]
            loop = [] if c is None else [p for p in loop if p[1] >= c - 1e-6]
            _ears(part, faces, flat)
        for c in at[(at > min(x) - 1e-7) & (at < max(x) + 1e-7)]:
            row = sorted({(p[3], p[0]) for p in _loop_points(f, x, q, on, corners) if abs(p[1] - c) < 1e-6})
            for (v0, a), (v1, b) in zip(row, row[1:]):
                pairs[min(a, b), max(a, b)] = (a, b, v0, v1)
    return np.array(mix), np.array(faces), np.array(flat), height, list(pairs.values())


def _loop_points(f, x, q, on, corners):
    for i, j in corners:
        a, b = int(f[i]), int(f[j])
        yield a, x[i], *q[i]
        for t, n in on.get((min(a, b), max(a, b)), {}).items():
            s = t if a < b else 1. - t
            yield n, x[i] + (x[j] - x[i]) * s, *(q[i] + (q[j] - q[i]) * s)


def _ears(loop, faces, flat):
    """Triangles of a small convex outline that may have points along its sides."""
    loop = list(loop)
    while len(loop) > 2:
        best, pick = -1., 0
        for k in range(len(loop)):
            a, b, c = loop[k - 1], loop[k], loop[(k + 1) % len(loop)]
            area = abs((b[2] - a[2]) * (c[3] - a[3]) - (b[3] - a[3]) * (c[2] - a[2]))
            rest = [p for p in loop if p is not b]
            # Never leave a remainder without area.
            if len(rest) > 2 and max(abs((rest[1][2] - rest[0][2]) * (p[3] - rest[0][3]) - (rest[1][3] - rest[0][3]) * (p[2] - rest[0][2]))
                                     for p in rest[2:]) < 1e-9:
                continue
            long = max((a[2] - b[2]) ** 2 + (a[3] - b[3]) ** 2, (b[2] - c[2]) ** 2 + (b[3] - c[3]) ** 2,
                       (c[2] - a[2]) ** 2 + (c[3] - a[3]) ** 2, 1e-12)
            if area / long > best:
                best, pick = area / long, k
        t = [loop[pick - 1], loop[pick], loop[(pick + 1) % len(loop)]]
        if best > 1e-4:
            faces.append([p[0] for p in t])
            flat.append([p[2:] for p in t])
        loop.pop(pick)


def shade(dye, height, left):
    """Darker in the grooves, rubbed on the ridges where the padding has gone flat."""
    dye = dye.copy()
    dye[:, :3] *= g.lerp(.50, 1.06, np.clip(height, 0., 1.) ** .6)[:, None]
    dye[:, 3] = np.maximum(dye[:, 3], .55 * (1. - left) * height)
    return dye


def cover(p, n, left, rules):
    """The smooth surface over the padding. Bands and patches lie on it and do not follow every channel."""
    return p + n * (rules['depth'] * left * .56)[..., None]


def relief(p, height, left, rules):
    """Metres that each point rises. The thread pulls the grooves in unevenly, which puckers the cloth beside them."""
    pull = .5 + .5 * g.noise(p, .011, rules['seed'] + 3)
    return rules['depth'] * left * (height - .40 - .35 * pull * g.step(.45, .0, height))


def stitches(name, a, b, n, start, end, weights, rules):
    """Running stitches along line segments a to b. start and end: metres along the sewing line at both ends."""
    pitch, rng = rules['pitch'], np.random.default_rng(rules['seed'] + 40)
    pts, table = [], []
    for p, q, m, s, e, w in zip(a, b, n, start, end, weights):
        if e < s:
            p, q, s, e = q, p, e, s
        long = np.linalg.norm(q - p)
        if long < 1e-5:
            continue
        way = (q - p) / long
        side = g.unit(np.cross(way, m)) * .0006
        for k in range(int(np.ceil(s / pitch - .5)), int(np.ceil(e / pitch - .5))):
            c = p + (q - p) * ((k + .5) * pitch - s) / max(e - s, 1e-9) + m * .0011
            half = way * pitch * rng.uniform(.16, .24)
            side_k = side + way * rng.normal() * .0002
            pts.append((c - half - side, c - half + side_k, c + half + side, c + half - side_k))
            table.append(w)
    pts = np.array(pts).reshape(-1, 3)
    f = np.arange(len(pts)).reshape(-1, 4)
    q = pts[f]
    turn = g.dot(np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0]).sum(axis=0), n.sum(axis=0))
    if turn < 0.:
        f = f[:, ::-1]
    uv = np.tile([[0., 0.], [.0016, 0.], [.0016, .006], [0., .006]], (len(f), 1, 1))
    return g.Piece(name + ' stitches', 'Rope', pts, f, uv, g.paint(pts, rules['thread'], rules['seed'], mottle=.2),
                   np.repeat(np.array(table), 4, axis=0), kind='lace')
