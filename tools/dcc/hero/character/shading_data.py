"""Shading helpers for the solid hair and the eyes: which section each triangle goes to, and which way the hair runs.

The painted strokes give the strand direction (structure tensor of the approved colour map, carried onto the surface
through the UVs). It is stored as vertex colour in the tangent plane, so the maps stay byte for byte as approved:
  R, G  direction along +U and along Unreal's +V, packed to 0..1        B  0 at the hairline, 1 from 8 mm into the hair
Plain Python. Run after read_source.py.
"""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import breadth_first_order, connected_components, dijkstra

from regions import EYE, HAIR, MAPS, WORK, classify, load, neighbours, weld

HAIRLINE = .008


def surface_axes(v, tri, uv):
    """3D derivatives of position along U and V for each triangle."""
    p = v[tri].astype('f8')
    a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    (s1, t1), (s2, t2) = (uv[:, 1] - uv[:, 0]).T, (uv[:, 2] - uv[:, 0]).T
    det = s1 * t2 - s2 * t1
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    return (a * t2[:, None] - b * t1[:, None]) / det[:, None], (b * s1[:, None] - a * s2[:, None]) / det[:, None]


def painted_lines(uv):
    """Structure tensor of the painted hair at each triangle, in U and V."""
    grey = np.asarray(Image.open(MAPS / 'T_HuaYan_Body_D.png').convert('L')).astype('f4')
    size = grey.shape[0]
    fine = gaussian_filter(grey, 1.)
    gy, gx = np.gradient(fine)
    gy = -gy  # V runs up, rows run down
    at = uv.mean(1) % 1.
    row = np.minimum(((1. - at[:, 1]) * size).astype(int), size - 1)
    col = np.minimum((at[:, 0] * size).astype(int), size - 1)
    return [gaussian_filter(t, 5.)[row, col].astype('f8') for t in (gx * gx, gx * gy, gy * gy)]


def strokes(v, tri, uv):
    """3x3 direction tensor per triangle: which way the strokes run on the surface, weighted by how clear they are."""
    xx, xy, yy = painted_lines(uv)
    angle = .5 * np.arctan2(2. * xy, xx - yy) + np.pi / 2.  # across the gradient
    clear = np.sqrt((xx - yy) ** 2 + 4. * xy ** 2) / (xx + yy + 4.)
    pu, pv = surface_axes(v, tri, uv)
    line = pu * np.cos(angle)[:, None] + pv * np.sin(angle)[:, None]
    line /= np.maximum(np.linalg.norm(line, axis=1), 1e-9)[:, None]
    return line[:, :, None] * line[:, None, :] * clear[:, None, None]


def smoothed(tensor, area, a, b, rounds):
    n = len(tensor)
    link = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr()
    spread = link @ diags(area)
    total = np.maximum(np.asarray(spread.sum(1)).ravel(), 1e-12)
    flat = tensor.reshape(n, 9)
    for _ in range(rounds):
        flat = .5 * flat + .5 * (spread @ flat) / total[:, None]
    return flat.reshape(n, 3, 3)


def directions(v, tri, uv):
    p = v[tri].astype('f8')
    normal = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    area = np.linalg.norm(normal, axis=1)
    normal /= np.maximum(area, 1e-14)[:, None]
    a, b, _ = neighbours(weld(v)[tri])
    tensor = strokes(v, tri, uv)
    centre = p.mean(1)
    fall = np.array([0., 0., 1.]) - normal * normal[:, [2]]  # the long lengths hang, however they are painted
    weight = .35 * np.clip((1.47 - centre[:, 2]) / .04, 0., 1.)
    tensor += fall[:, :, None] * fall[:, None, :] * weight[:, None, None]
    tensor = smoothed(tensor, area, a, b, 24)
    side = np.eye(3) - normal[:, :, None] * normal[:, None, :]
    _, vectors = np.linalg.eigh(side @ tensor @ side)
    line = vectors[:, :, 2]
    # A line has two ends. Walk over the surface and give neighbours the same one, then point the fall downward.
    n = len(tri)
    graph = coo_matrix((np.ones(len(a)), (a, b)), (n, n)).tocsr()
    _, group = connected_components(graph, False)
    for part in np.unique(group):
        members = np.nonzero(group == part)[0]
        start = members[np.argmin(centre[members, 2])]
        if line[start, 2] > 0:
            line[start] *= -1.
        order, parent = breadth_first_order(graph, start, directed=False)
        for one in order[1:]:
            if line[one] @ line[parent[one]] < 0.:
                line[one] *= -1.
    return line, normal, area


def corner_frame(v, tri, uv, loops, area, normals):
    """Tangent along +U and along Unreal's +V at each corner, averaged as the engine does over a UV point."""
    pu, pv = surface_axes(v, tri, uv)
    key = np.unique(np.round(np.c_[v[tri].reshape(-1, 3) * 1e5, uv.reshape(-1, 2) * 1e6]).astype('i8'), axis=0,
                    return_inverse=True)[1].ravel()
    out = []
    n = normals[loops].reshape(-1, 3)
    for axis in (pu, -pv):
        axis = axis / np.maximum(np.linalg.norm(axis, axis=1), 1e-12)[:, None] * area[:, None]
        total = np.zeros((key.max() + 1, 3))
        np.add.at(total, key, np.repeat(axis, 3, axis=0))
        t = total[key]
        t -= n * (t * n).sum(1, keepdims=True)
        out.append(t / np.maximum(np.linalg.norm(t, axis=1), 1e-12)[:, None])
    return out[0], out[1]


def main():
    body, label = classify()
    v = body['v']
    hair = label == HAIR
    tri, loops = body['t'][hair], body['l'][hair]
    uv = body['uv'][loops].astype('f8')
    line, _, area = directions(v, tri, uv)
    index = weld(v)
    point = np.zeros((index.max() + 1, 3))
    np.add.at(point, index[tri].ravel(), np.repeat(line * area[:, None], 3, axis=0))
    at = point[index[tri].ravel()]
    own = np.repeat(line, 3, axis=0)
    at = np.where((at * own).sum(1, keepdims=True) < 0., own, at)
    at /= np.maximum(np.linalg.norm(at, axis=1), 1e-12)[:, None]
    along_u, along_v = corner_frame(v, tri, uv, loops, area, body['loop_n'])
    flat = np.c_[(at * along_u).sum(1), (at * along_v).sum(1)]
    flat /= np.maximum(np.linalg.norm(flat, axis=1), 1e-9)[:, None]
    # Distance into the hair, so shading can ease in from the skin instead of changing on a triangle edge.
    ends = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    edge, one = np.unique(np.sort(index[ends], axis=1), axis=0, return_index=True)
    size = np.linalg.norm(v[ends[one, 0]] - v[ends[one, 1]], axis=1) + 1e-7
    n = index.max() + 1
    graph = coo_matrix((size, (edge[:, 0], edge[:, 1])), (n, n)).tocsr()
    rest = body['t'][(body['m'] == 0) & ~hair]
    depth = dijkstra(graph, directed=False, indices=np.intersect1d(index[tri], index[rest]), min_only=True)
    colour = np.ones((len(body['uv']), 4), 'f4')
    colour[:, :2] = .5, 1.
    colour[loops.ravel(), :2] = flat * .5 + .5
    colour[loops.ravel(), 2] = np.clip(depth[index[tri].ravel()] / HAIRLINE, 0., 1.)
    strands = load('HuaYan_Lashes')
    links = weld(strands['v'])[strands['t']]
    n = links.max() + 1
    group = connected_components(coo_matrix((np.ones(2 * len(links)), (links[:, [0, 1]].ravel(), links[:, [1, 2]].ravel())),
                                            (n, n)), False)[1][links[:, 0]]
    lash = np.zeros(len(links), bool)
    for part in np.unique(group):
        mine = group == part
        x, y, z = strands['v'][strands['t'][mine]].reshape(-1, 3).mean(0)
        lash[mine] = 1.47 < z < 1.52 and y < -.085 and abs(x) < .065
    np.savez(WORK / 'shading.npz', colour=colour, hair=hair, eye=label == EYE, lash=lash, line=line)
    print('HERO shading', int(hair.sum()), 'hair,', int((label == EYE).sum()), 'eye and', int(lash.sum()), 'lash triangles')


if __name__ == '__main__':
    main()
