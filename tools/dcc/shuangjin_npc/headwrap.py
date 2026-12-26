"""Match the two halves of the signal keeper's headwrap.

The front and back of the cloth were painted on separate charts, with a hard
step in brightness and hue over each ear and soot-dark patches behind it.
Even out the broad tone of each chart and leave folds and weave alone.
Points are thousandths of fitted height from the nose.
"""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import topknot
from figure import step
from finish import raster

# Depth and height along the lower edge, from the brow round to the nape.
EDGE = ((30, 37, 56, 66, 77, 87, 92, 105, 118),
        (31, 27, 22.5, 17.5, 16, 9, 4, -1, -4))
CELL = 2.5


def cloth(q):
    """Cover of the wrap, clear of the locks below and the knot behind."""
    from mend import swept
    over = q[:, 2] - np.interp(q[:, 1], *EDGE)
    cover = step(.2, 1.8, over) * step(140., 130., q[:, 1])
    return cover * step(-1., 1.5, swept(q, topknot.KNOTS[23]['path']))


def _charts(tri, uv):
    """Number the texture islands of the triangles."""
    keys = np.column_stack((tri.ravel(), np.round(uv.reshape(-1, 2)*2.e5).astype(int)))
    corner = np.unique(keys, axis=0, return_inverse=True)[1].reshape(-1, 3)
    a, b = corner.ravel(), np.roll(corner, 1, axis=1).ravel()
    count = corner.max() + 1
    graph = csr_matrix((np.ones(len(a)), (a, b)), shape=(count, count))
    return connected_components(graph, directed=False)[1][corner[:, 0]]


def _broad(points, colour, weight, sigma):
    """Gaussian average of weighted cells about each cell."""
    tree = cKDTree(points)
    out = np.empty_like(colour)
    for n, near in enumerate(tree.query_ball_point(points, 2.4*sigma)):
        w = weight[near]*np.exp(-.5*((points[near]-points[n])**2).sum(1)/sigma**2)
        out[n] = (colour[near]*w[:, None]).sum(0) / w.sum()
    return out


def even(v, tri, uv, base):
    x, y, z = v[tri].mean(1).T
    near = (z > -8.) & (z < 110.) & (y < 140.) & (y > -10.) & (abs(x) < 75.)
    faces, chart = v[tri[near]], uv[near]
    island = _charts(tri[near], chart)
    image = base['D']
    size = len(image)
    parts = []
    for j, r, c, w in raster(chart*[size, -size] + [-.5, size-.5], size):
        q = np.einsum('ijk,ij->ik', faces[j], w)
        # The ears stand against the cloth, so leave skin tones out.
        warm = image[r, c, 0].astype(float) - image[r, c, 2]
        cover = cloth(q) * step(12., 3., warm)
        on = cover > .01
        parts.append((r[on], c[on], q[on], cover[on], island[j[on]]))
    r, c, q, cover, part = (np.concatenate(p) for p in zip(*parts))
    rgb = image[r, c, :3].astype(float)
    key = np.column_stack((part, np.floor(q/CELL).astype(int)))
    cells, at = np.unique(key, axis=0, return_inverse=True)
    at = at.ravel()
    weight = np.bincount(at, cover) + 1.e-6

    def mean(values):
        return np.column_stack([np.bincount(at, values[:, k]*cover) for k in range(3)]) / weight[:, None]

    spot, tone = mean(q), mean(rgb)
    local = np.empty_like(tone)
    for n in np.unique(cells[:, 0]):
        mine = cells[:, 0] == n
        local[mine] = _broad(spot[mine], tone[mine], weight[mine], 4.5)
    # Aim between the overall colour of the cloth and its slowest variation.
    clean = np.median(tone[(tone[:, 2]-tone[:, 1]) > 14.], axis=0)
    target = .7*clean + .3*_broad(spot, tone, weight, 14.)
    gain = (target/np.maximum(local, 6.)).clip(.45, 2.6)
    # Read the gain between cells of the same chart, so no cell shows.
    out = rgb.copy()
    for n in np.unique(part):
        mine, source = part == n, cells[:, 0] == n
        k = min(8, source.sum())
        d, i = cKDTree(spot[source]).query(q[mine], k=k)
        d, i = d.reshape(-1, k), i.reshape(-1, k)
        w = np.exp(-.5*(d/2.2)**2) + 1.e-9
        g = (gain[source][i]*w[..., None]).sum(1)/w.sum(1)[:, None]
        out[mine] = rgb[mine]*g
    image[r, c, :3] = np.rint(rgb + (out-rgb)*cover[:, None]).clip(0, 255)
