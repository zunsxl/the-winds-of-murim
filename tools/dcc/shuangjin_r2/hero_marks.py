"""Hua Yan's landmarks on the frontal face chart, registered beside those of the residents.

Her body has one atlas and no face chart of its own. The first pass measured both
lids on the turned face island (huayan_relief.EYES). Those knots go through the mesh
to the frontal chart here. Brows and lips were read off the chart by eye.
`register()` adds person 25 to the tables in memory, so every face tool can work on
her without knowing her.
"""
from types import SimpleNamespace

import numpy as np

import core
import face_chart as fc

I = 25
PERSON = SimpleNamespace(i=I, key='HuaYan', height=1.6801, stem='SK_SJ_25_HuaYan')
NOSE = np.array((.000943, -.136707, 1.461734))      # chart origin, metres
# Face island pixels of the first pass: x to the viewer's right, upper and lower lid, iris centre and radius.
EYES = (((193, 217, 250, 285, 320, 354, 385), (224, 218, 210, 207, 209, 224, 247),
         (224, 241, 253, 258, 257, 253, 247), (289., 223., 41.2)),
        ((645, 675, 704, 737, 771, 805, 837), (247, 225, 212, 207, 209, 218, 225),
         (247, 253, 256, 258, 253, 241, 225), (733., 223., 41.5)))
BROWS = ((108., 57., 4., 66., 63.5, 60.5, 58.5, 59.5), (149., 199., 4., 65.5, 62.5, 60., 58.5, 61.))
LIPS = (93., 161., (170.5, 171.7, 171.6, 172.3, 171.9, 171.7, 169.5), 9., 12., 1.)
FOLD = 4.4


def island_uv(x, y):
    """Texture coordinates of a pixel on the turned face island."""
    return np.stack(((3053.5 - np.asarray(y, 'd'))/4096., (3291.5 - np.asarray(x, 'd'))/4096.), -1)


def place(head, uv):
    """Chart position of texture points on the front of her face."""
    q = head.to_chart(head.v)[head.tri]
    front = np.flatnonzero(~head.face & (q[..., 2].max(1) < 90.) & (q[..., 1].min(1) > 40.) & (q[..., 1].max(1) < 220.))
    a, b, c = head.uv[front].transpose(1, 0, 2)
    e, f = b - a, c - a
    det = e[:, 0]*f[:, 1] - e[:, 1]*f[:, 0]
    det = np.where(abs(det) < 1e-14, np.nan, det)
    out = []
    for p in np.atleast_2d(uv):
        d = p - a
        s, t = (d[:, 0]*f[:, 1] - d[:, 1]*f[:, 0])/det, (d[:, 1]*e[:, 0] - d[:, 0]*e[:, 1])/det
        w = np.stack((1. - s - t, s, t), 1)
        k = np.nanargmax(w.min(1))
        if w[k].min() < -.02:
            raise ValueError(f'No skin at texture point {p}')
        out.append(w[k]@q[front[k]])
    return np.array(out)


def curve(x, xs, ys):
    """A smooth line through knots, with the slopes of a parabola through each three of them."""
    h, d = np.diff(xs), np.diff(ys)/np.diff(xs)
    m = np.empty(len(xs))
    m[1:-1] = (h[1:]*d[:-1] + h[:-1]*d[1:])/(h[1:] + h[:-1])
    m[0], m[-1] = 2.*d[0] - m[1], 2.*d[-1] - m[-2]
    k = np.clip(np.searchsorted(xs, x) - 1, 0, len(h) - 1)
    t = ((x - xs[k])/h[k]).clip(0., 1.)
    return ((1 + 2*t)*(1-t)**2*ys[k] + t*(1-t)**2*h[k]*m[k] + t*t*(3 - 2*t)*ys[k+1] + t*t*(t-1)*h[k]*m[k+1])


def measure(head):
    """Both lid lines on the chart: knots from left to right, upper and lower heights, iris centre and radius."""
    out = []
    for xs, top, low, (cx, cy, r) in EYES:
        up, down = place(head, island_uv(xs, top)), place(head, island_uv(xs, low))
        c = place(head, island_uv((cx, cx - r*.9, cx + r*.9, cx, cx), (cy, cy, cy, cy - 10., cy + 30.)))
        across = np.linspace(up[0, 0], up[-1, 0], 25)
        line = lambda q: curve(across, *q[np.argsort(q[:, 0]), :2].T)
        out.append(dict(x=across, top=line(up), low=line(down), centre=c[0, :2],
                        iris=(c[2, 0] - c[1, 0])/1.8, corners=(up[0], up[-1])))
    return out


def register(head):
    """Add her to the landmark tables of the face tools. Safe to call twice."""
    eyes = measure(head)
    marks = []
    for eye in eyes:
        (lx, ly, _), (rx, ry, _) = eye['corners']
        spare = (rx - lx)*(1./.932 - 1.)*.5             # the tables hold corners a little outside the real ones
        marks.append((lx - spare, ly, rx + spare, ry))
    fc.LANDMARKS[I] = (*marks, 10., 0., 100)
    iris = np.mean([e['iris'] for e in eyes])/1.055
    fc.LIDS[I] = (0., FOLD, iris)
    fc.LIPS[I] = LIPS
    fc.TRACES[I] = BROWS
    usual = getattr(fc.contours, 'usual', fc.contours)

    def contours(i, side, x, y):
        if i != I:
            return usual(i, side, x, y)
        e = eyes[side]
        lx, _, rx, _ = marks[side]
        t = .5 + (-1. if side else 1.)*(x - (lx + rx)*.5)/((rx - lx)*.932)
        v = np.clip(t, 0., 1.)
        at = np.clip(x, e['x'][0], e['x'][-1])
        k = fc.LIDS[I][2]*1.055
        return (t, 4.*v*(1. - v), y - np.interp(at, e['x'], e['top']), np.interp(at, e['x'], e['low']) - y,
                (x - e['centre'][0])/k, (y - e['centre'][1])/k)
    contours.usual = usual
    fc.contours = contours
    return eyes


def head_of(v, tri, uv, other):
    """`other` marks triangles that use the jewellery or strip atlas instead of the body's."""
    return fc.Head(PERSON, np.asarray(v, 'd'), tri.astype('i8'), uv.astype('d'), np.asarray(other, bool), NOSE.copy())
