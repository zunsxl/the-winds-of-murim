"""Restore loose side locks where the body bake picked up cheek colour."""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from figure import step
from finish import raster


# Landmarks on the individual locks in thousandths of standing height,
# relative to the nose. The last column is the distance along the lock.
MARKS = {
    21: [(-44, 35, 19, 11), (-43, 37, 9, 12), (-42, 39, 2, 10),
         (-40, 41, -6, 10), (42, 32, 10, 13), (44, 35, 2, 12), (46, 39, -7, 11)],
    23: [(-45, 37, 25, 9), (-48, 37, 15, 13), (-51, 38, 6, 11),
         (-41, 80, -35, 12), (-40, 80, -38, 10)],
}


def weight(i, v, tri):
    # Use connectivity so an adjacent cheek cannot inherit pigment across
    # the air gap between skin and the narrow, free-standing tip.
    x, y, z = v.T
    local = (abs(x) > 25) & (y > 20) & (y < 97) & (abs(z) < 55)
    t = tri[local[tri].all(1)]
    edges = np.column_stack((t.ravel(), np.roll(t, 1, axis=1).ravel()))
    a, b = np.unique(np.sort(edges, axis=1), axis=0).T
    graph = csr_matrix((np.linalg.norm(v[a] - v[b], axis=1), (a, b)), shape=(len(v), len(v)))
    marks = np.asarray(MARKS[i])
    seeds = cKDTree(v).query(marks[:, :3])[1]
    distances = dijkstra(graph, directed=False, indices=seeds, limit=marks[:, 3].max())
    mask = step(1., .60, distances / marks[:, 3, None]).max(axis=0)
    if i == 21:
        # This wisp and the cheek share vertices at the temple.
        edge = np.interp(z, [-15, -10, -5, 0, 5, 10, 15, 20, 25],
                         [-36, -37.3, -38, -39, -39.9, -40.4, -41, -41.5, -42])
        mask *= np.where(x < 0, step(edge + .3, edge - 1., x), step(38., 41., x))
    return mask


def retouch(i, f, hands, base, strength):
    if i not in MARKS:
        return strength
    v = (hands['v'] - f.nose) * 1000.
    tri = hands['tri']
    mask = weight(i, v, tri)
    active = (mask[tri] > 0).any(axis=1)
    uv, faces = hands['uv'][active], tri[active]
    pigment = np.array([23., 21., 20.] if i == 21 else [41., 41., 45.])
    for size in {len(im) for im in base.values()}:
        pixels = uv * [size, -size] + [-.5, size-.5]
        covered = np.zeros((size, size), dtype=bool)
        for j, r, c, w in raster(pixels, size):
            alpha = (mask[faces[j]] * w).sum(1)[:, None]
            covered[r, c] = alpha[:, 0] > .75
            for tag, im in base.items():
                if len(im) != size:
                    continue
                src = im[r, c].astype('f')
                if tag == 'D':
                    # Preserve cool reflections and the original grooves.
                    red = step(1., 20., src[:, 0] - src[:, 2])[:, None]
                    dst = src + red * (pigment + .065 * (src.mean(1, keepdims=True) - 60.) - src)
                elif tag == 'MSK':
                    dst = np.array([0., 0., 238.])
                elif tag == 'ORM':
                    dst = src.copy()
                    dst[:, 1:] = [152., 0.]
                else:
                    continue
                im[r, c] = np.clip(np.rint(src + alpha * (dst - src)), 0, 255).astype('uint8')
        # Fill the narrow gutters between UV islands for bilinear sampling.
        r, c = np.nonzero(covered)
        for dr, dc in ((-1,-1), (-1,1), (1,-1), (1,1), (-1,0), (1,0), (0,1), (0,-1)):
            rr, cc = np.clip(r+dr, 0, size-1), np.clip(c+dc, 0, size-1)
            pad = ~covered[rr, cc]
            for tag, im in base.items():
                if len(im) == size and tag != 'N':
                    im[rr[pad], cc[pad]] = im[r[pad], c[pad]]
    return mask if strength is None else np.maximum(mask, strength)
