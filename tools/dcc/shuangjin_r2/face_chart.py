"""The frontal face chart shared by the maps, the mesh work and the rig.

The first pass measured every lid, brow and lip on this chart: 256 units
across 0.11 of the standing height, centred on the nose. X runs to the
viewer's right, Y down and depth away from the viewer, all in units. NumPy
only, so it runs in Python 3.12 and in Blender 5.2.
"""
import ast
from dataclasses import dataclass
import json
import struct

import numpy as np

import core
from cornea import LANDMARKS, LIDS, contours
from figure import Figure, step
from mouth import LIPS, contact

UNITS = 256.
WINDOW = .11


def table(module, name):
    """Read a landmark table from a first pass module whose imports need SciPy."""
    tree = ast.parse((core.FIRST / f'{module}.py').read_text(encoding='utf-8'))
    return next(ast.literal_eval(n.value) for n in tree.body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == name)


TRACES = table('brows', 'TRACES')
MOUSTACHE, BEARD = table('whiskers', 'MOUSTACHE'), table('whiskers', 'BEARD')
SIDES = ('Right', 'Left')   # The person's own sides, in order of the chart from left to right.


@dataclass
class Head:
    """One person's body mesh in bind pose, metres, with its frontal chart."""
    p: object
    v: np.ndarray       # vertices, metres
    tri: np.ndarray
    uv: np.ndarray      # per corner, V up
    face: np.ndarray    # triangles on the face chart
    nose: np.ndarray    # chart origin, metres

    @property
    def unit(self):
        """Metres in one chart unit."""
        return self.p.height*WINDOW/UNITS

    def to_chart(self, v):
        q = (np.asarray(v, 'd') - self.nose)/self.unit
        return np.stack((q[..., 0] + 128., 128. - q[..., 2], q[..., 1]), -1)

    def to_world(self, q):
        q = np.asarray(q, 'd')
        return np.stack((q[..., 0] - 128., q[..., 2], 128. - q[..., 1]), -1)*self.unit + self.nose


def origin(p, v):
    return Figure(p, np.asarray(v, 'd')/p.height).nose*p.height


def pinned(p):
    """Read the body of the pinned delivery, welded, without Blender."""
    raw = (core.PINNED_STAGE / 'GLB' / f'{p.stem}.glb').read_bytes()
    size = struct.unpack('<I', raw[12:16])[0]
    doc, data = json.loads(raw[20:20+size]), raw[28+size:]
    kinds = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}
    width = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

    def read(k):
        a = doc['accessors'][k]
        view = doc['bufferViews'][a['bufferView']]
        n = width[a['type']]
        start = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.frombuffer(data, kinds[a['componentType']], a['count']*n, start).reshape(-1, n)

    points, tris, uvs, face = [], [], [], []
    count = 0
    for prim in next(m for m in doc['meshes'] if m['name'].endswith('_Body'))['primitives']:
        q = read(prim['attributes']['POSITION'])
        t = read(prim['indices']).reshape(-1, 3).astype('i8')
        uv = read(prim['attributes']['TEXCOORD_0'])[t].astype('d')
        uv[..., 1] = 1. - uv[..., 1]
        points.append(np.stack((q[:, 0], -q[:, 2], q[:, 1]), 1))
        tris.append(t + count)
        uvs.append(uv)
        face.append(np.full(len(t), doc['materials'][prim['material']]['name'].endswith('_Face')))
        count += len(q)
    v, ids = np.unique(np.vstack(points), axis=0, return_inverse=True)
    v = v.astype('d')
    return Head(p, v, ids.reshape(-1)[np.vstack(tris)], np.vstack(uvs), np.concatenate(face), origin(p, v))


def raster(points, shape):
    """Yield triangle, row, column and barycentric weights of covered texels."""
    height, width = (shape, shape) if np.isscalar(shape) else shape
    low = np.maximum(0, np.ceil(points.min(1))).astype('i8')
    high = np.minimum([width-1, height-1], np.floor(points.max(1))).astype('i8')
    span = np.maximum(high - low + 1, 0)
    area = span[:, 0]*span[:, 1]
    ids = np.flatnonzero(area)
    cuts = np.cumsum(area[ids])//400000
    for batch in np.split(ids, np.where(np.diff(cuts))[0] + 1):
        if not len(batch):
            continue
        n = area[batch]
        j = np.repeat(batch, n)
        k = np.arange(len(j)) - np.repeat(np.cumsum(n) - n, n)
        col, row = low[j, 0] + k % span[j, 0], low[j, 1] + k//span[j, 0]
        a = points[j, 0]
        (x, y), (u, v) = (points[j, 1] - a).T, (points[j, 2] - a).T
        dx, dy = col - a[:, 0], row - a[:, 1]
        det = x*v - y*u
        det[abs(det) < 1e-9] = np.nan
        s, t = (dx*v - dy*u)/det, (dy*x - dx*y)/det
        hit = (s >= -1e-5) & (t >= -1e-5) & (s + t <= 1.00001)
        yield j[hit], row[hit], col[hit], np.stack((1. - s - t, s, t), 1)[hit]


def sample(image, x, y):
    """Bilinear lookup at pixel coordinates measured from texel centres."""
    h, w = image.shape[:2]
    x, y = np.clip(x, 0., w - 1.001), np.clip(y, 0., h - 1.001)
    c, r = x.astype('i8'), y.astype('i8')
    a, b = x - c, y - r
    if image.ndim == 3:
        a, b = a[..., None], b[..., None]
    top = image[r, c]*(1. - a) + image[r, c+1]*a
    low = image[r+1, c]*(1. - a) + image[r+1, c+1]*a
    return top*(1. - b) + low*b


def turned(q, degrees):
    """Chart points seen from the side. Positive angles look at the chart's right, the person's left."""
    a = np.radians(degrees)
    x, d = q[..., 0] - 128., q[..., 2] - 90.
    return np.stack((x*np.cos(a) - d*np.sin(a)*-1. + 128., q[..., 1], d*np.cos(a) - x*np.sin(a) + 90.), -1)


def front(head, maps, size=1024, turn=0.):
    """Look straight at the face, or from an angle. `maps` holds the face and body image of a tag.

    Returns the colours, the depth in units and the frontmost triangle.
    """
    q = turned(head.to_chart(head.v), turn)[head.tri]
    keep = np.flatnonzero((q[..., :2].max((1, 2)) > 0) & (q[..., 0].min(1) < 256) & (q[..., 1].min(1) < 256)
                          & (q[..., 0].max(1) > 0) & (q[..., 1].max(1) > 0) & (q[..., 2].mean(1) < 150))
    pts = q[keep, :, :2]*(size/UNITS) - .5
    depth = np.full((size, size), 1e9)
    owner = np.full((size, size), -1)
    out = np.zeros((size, size, maps[0].shape[2]), 'f')
    for j, r, c, w in raster(pts, size):
        d = (q[keep[j], :, 2]*w).sum(1)
        np.minimum.at(depth, (r, c), d)
        win = d <= depth[r, c] + 1e-6
        j, r, c, w = keep[j[win]], r[win], c[win], w[win]
        owner[r, c] = j
        at = np.einsum('ijk,ij->ik', head.uv[j], w)
        for k, image in enumerate(maps):
            pick = head.face[j] == (k == 0)
            h, wd = image.shape[:2]
            out[r[pick], c[pick]] = sample(image, at[pick, 0]*wd - .5, (1. - at[pick, 1])*h - .5)
    return out, depth, owner
