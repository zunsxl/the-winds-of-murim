"""Small relief on Hua Yan's existing face mesh, in Blender metres.

The silhouette, frontal projection and UVs stay fixed. This module can be
used in Blender without importing the offline portrait baker or SciPy.
"""
import numpy as np


# Same quarter-turned 4096 atlas crop and measured landmarks as
# huayan_portrait. The eye material slot alone misses both irises.
EYES = (
    ([193, 217, 250, 285, 320, 354, 385],
     [224, 218, 210, 207, 209, 224, 247], [224, 241, 253, 258, 257, 253, 247],
     289., 223., 41.2),
    ([645, 675, 704, 737, 771, 805, 837],
     [247, 225, 212, 207, 209, 218, 225], [247, 253, 256, 258, 253, 241, 225],
     733., 223., 41.5),
)


def _curve(knots, heights, x):
    """Shape-preserving cubic through the lid, clamped at the corners."""
    h = np.diff(knots)
    d = np.diff(heights) / h
    m = np.zeros(len(knots))
    for j in range(1, len(knots) - 1):
        if d[j - 1] * d[j] > 0:
            a = 2 * h[j] + h[j - 1]
            b = h[j] + 2 * h[j - 1]
            m[j] = (a + b) / (a / d[j - 1] + b / d[j])
    for j, k in ((0, 1), (-1, -2)):
        end = d[j] + h[j] * (d[j] - d[k]) / (h[j] + h[k])
        m[j] = np.sign(d[j]) * np.clip(np.sign(d[j]) * end, 0., 3 * abs(d[j]))
    x = np.clip(x, knots[0], knots[-1])
    j = np.clip(np.searchsorted(knots, x) - 1, 0, len(h) - 1)
    t = (x - np.asarray(knots)[j]) / h[j]
    y = np.asarray(heights)
    return (y[j] + (y[j + 1] - y[j]) * t*t*(3. - 2.*t)
            + h[j] * t * (1. - t) * ((1. - t) * m[j] - t * m[j + 1]))


def upper_y(side, x):
    """Upper lash line in portrait pixels. Side 0 is on the viewer's left."""
    knots, above = EYES[side][:2]
    return _curve(knots, above, x)


def _fade(a, b, x):
    t = np.clip((x - a) / (b - a), 0., 1.)
    return t*t*(3. - 2.*t)


def _depth(x, y):
    """Positive millimetres toward camera, eased out before the split brow."""
    relief = np.zeros_like(x, dtype=float)
    for side, (knots, _, below, cx, cy, radius) in enumerate(EYES):
        t = (x - knots[0]) / (knots[-1] - knots[0])
        span = np.clip(4. * t * (1. - t), 0., 1.)
        up = y - upper_y(side, x)
        down = _curve(knots, below, x) - y
        mask = span * _fade(-27., -10., up) * _fade(-32., -10., down)
        # The original sockets are recessed. Support the exposed cornea
        # without pulling forward the already prominent brow overhang.
        iris = np.exp(-((x - cx) / (1.24 * radius))**2 - ((y - cy - 9.) / 23.)**2)
        roll = .24 * np.exp(-((up + 3.) / 10.)**2)
        roll += .32 * np.exp(-((down + 6.) / 13.)**2)
        # Keep the approved normals and light angle over each amber iris.
        exposure = _fade(.95, 1.56, np.hypot(x-cx, y-cy)/radius)
        relief += mask * exposure * (.30 * iris + roll)

    # Existing lip contact has its own vertex row. The adjacent rows lie
    # 15 to 30 texels away, so leave fine creases to the normal map.
    edge = abs(x - 514.) / 160.
    seam = 641. - 5. * edge**3 - 3. * np.exp(-((x - 470.) / 28.)**2)
    seam += 1.23 * np.sin((x - 480.) * .057)
    s = y - seam
    lips = _fade(1., .45, edge) * _fade(55., 31., abs(s))
    relief += lips * (.15 * np.exp(-((s + 16.) / 14.)**2)
                      + .24 * np.exp(-((s - 24.) / 16.)**2)
                      - .20 * np.exp(-(s / 8.)**2))
    return relief


def sculpt(v, tri, uv, mat):
    """Copy the body and apply one Y offset per welded face vertex."""
    result = np.array(v, copy=True)
    face = (mat <= 1) & (v[tri, 2].min(1) > 1.38) & (v[tri, 1].max(1) < -.055)
    atlas = uv[face]
    chart = np.stack((3291.5 - 4096 * atlas[..., 1], 3053.5 - 4096 * atlas[..., 0]), -1)
    main = ((chart > 0.) & (chart < 1024.)).all(axis=(1, 2))
    ids, first = np.unique(tri[face][main].ravel(), return_index=True)
    x, y = chart[main].reshape(-1, 2)[first].T
    result[ids, 1] -= .001 * _depth(x, y)
    return result
