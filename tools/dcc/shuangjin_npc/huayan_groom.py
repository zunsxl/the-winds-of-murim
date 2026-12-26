"""Project Hua Yan's denser Tripo hair colour to the original opaque hair islands.

Uses decoded upscale.npz in metres after multiplying by 1.68. The target
mesh, texture layout and separate accessories stay unchanged.
"""
import io
import json
import struct

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

from finish import raster
from huayan_portrait import WORK, smooth
from huayan_fibres import _coverage

# Only two upper bun locks. The source has additional accessories covering
# the temple and nape, which would be painted into the hair on transfer.
LOCKS = ((844, 814, 35, 80), (802, 813, 27, 52))


def colour():
    glb = (WORK / 'upscale.glb').read_bytes()
    size = struct.unpack_from('<I', glb, 12)[0]
    doc = json.loads(glb[20:20 + size])
    key = doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']
    view = doc['bufferViews'][doc['images'][doc['textures'][key]['source']]['bufferView']]
    offset = 28 + size + view.get('byteOffset', 0)
    im = Image.open(io.BytesIO(glb[offset:offset + view['byteLength']]))
    if im.size != (8192, 8192):
        raise ValueError(im.size)
    # The two locks occupy nearly four times as many texels along either
    # axis in the source. Prefilter before bilinear sampling on the 4K sheet.
    return np.asarray(im.resize((3072, 3072), Image.Resampling.LANCZOS))


def unit(v):
    return v / np.maximum(1.e-16, np.linalg.norm(v, axis=-1, keepdims=True))


def match(points, normals):
    """Closest point among nearby triangles. Penalize back-facing candidates."""
    src = np.load(WORK / 'upscale.npz')
    tri = src['v'][src['tri']].astype('d') * 1.68
    selected = tri[:, :, 2].max(1) > 1.34
    tri = tri[selected]
    a, b, c = tri.transpose(1, 0, 2)
    e, f = b - a, c - a
    n = unit(np.cross(e, f))
    tree = cKDTree(tri.mean(1))
    tex = src['uv'][selected]
    coords = np.empty((len(points), 2))
    distance = np.empty(len(points))
    alignment = np.empty(len(points))
    for start in range(0, len(points), 4096):
        s = slice(start, start + 4096)
        p = points[s, None]
        idx = tree.query(points[s], k=28)[1]
        # Plane projection inside triangles and closest points on edges.
        normal = n[idx]
        delta = p - a[idx]
        d = (normal * delta).sum(2)
        candidates = tri[idx]
        corners = np.roll(candidates, -1, axis=2)
        edges = corners - candidates
        q = p[:, :, None] - candidates
        inside = (np.cross(edges, q)*normal[:, :, None]).sum(3).min(2) >= 0.
        t = np.clip((q*edges).sum(3) / np.maximum(1.e-15, (edges**2).sum(3)), 0., 1.)
        gaps = ((q-t[..., None]*edges)**2).sum(3)
        sq = np.where(inside, d*d, gaps.min(2))
        dot = (normals[s, None]*normal).sum(2)
        score = sq + (.0005*(1-dot))**2
        hit = np.arange(len(p)), score.argmin(1)
        j = idx[hit]
        edge = gaps[hit].argmin(1)
        row = np.arange(len(p)), edge
        position = candidates[hit][row] + t[hit][row][:, None]*edges[hit][row]
        position = np.where(inside[hit][:, None], points[s] - d[hit][:, None]*n[j], position)
        w = position - a[j]
        denom = np.maximum(1.e-15, (np.cross(e[j], f[j])*n[j]).sum(1))
        u = (np.cross(w, f[j])*n[j]).sum(1)/denom
        v = (np.cross(e[j], w)*n[j]).sum(1)/denom
        coords[s] = np.einsum('ij,ijk->ik', np.stack([1-u-v,u,v], axis=1), tex[j])
        distance[s] = np.sqrt(sq[hit])
        alignment[s] = dot[hit]
    return coords, distance, alignment


def samples():
    body = np.load(WORK / 'body.npz')
    v, tri, uv, mat = (body[k] for k in ('v', 'tri', 'uv', 'mat'))
    eligible = (mat == 2) & (v[tri, 2].min(1) > 1.542)
    p = uv*[4096., -4096.] + [-.5, 4095.5]
    eligible &= np.ptp(p, axis=1).max(1) < 300
    weight = np.zeros((4096, 4096), 'f')
    for x, y, w, h in LOCKS:
        yy, xx = np.mgrid[-h:h, -w:w]
        strength = np.clip((1-(xx/w)**4-(yy/h)**4)*1.85, 0, 1)
        patch = weight[y-h:y+h, x-w:x+w]
        np.maximum(patch, strength, out=patch)
    weight *= _coverage(v, tri, uv, mat)
    xyz = v[tri[eligible]]
    face_n = unit(np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]))
    rows = []
    for j, y, x, bary in raster(p[eligible], 4096):
        ok = weight[y, x] > 0.
        points = np.einsum('ij,ijk->ik', bary[ok], xyz[j[ok]])
        rows.append((y[ok], x[ok], points, face_n[j[ok]]))
    y, x, points, normals = (np.concatenate(items) for items in zip(*rows))
    coord, dist, dot = match(points, normals)
    im = colour()
    xy = coord * [3072., -3072.] + [-.5, 3071.5]
    new = np.stack([map_coordinates(ch, xy[:, ::-1].T, order=1, mode='nearest')
                    for ch in im.transpose(2, 0, 1)], axis=1)
    return y, x, weight[y, x], new, dist, dot


def repair(pixels):
    """Apply to the 4096 RGB body albedo after the fibres pass."""
    if pixels.dtype != np.uint8 or pixels.shape != (4096, 4096, 3):
        raise ValueError('Expected a 4K RGB byte atlas')
    result = pixels.copy()
    y, x, weight, source, dist, dot = samples()
    # Downweight tangential projection, depth mismatches between the original
    # and cleaned locks, and the narrow valleys where the two nearly touch.
    confidence = smooth(.42, .84, dot) * smooth(.009, .005, dist)
    row, col = y-y.min()+8, x-x.min()+8
    region = np.zeros((row.max()+9, col.max()+9), 'f')
    region[row, col] = confidence
    feather = smooth(0., 5., distance_transform_edt(region > .15))
    mix = weight * gaussian_filter(region, 1.8)[row, col] * feather[row, col]
    base = pixels[y, x].astype('f')
    # Smooth small hit discontinuities where the nearest strand switches.
    projected = np.zeros((*region.shape, 3), 'f')
    projected[row, col] = source * confidence[:, None]
    rgb = gaussian_filter(projected, (.71, .71, 0))[row, col]
    rgb /= gaussian_filter(region, .71)[row, col, None].clip(.01)
    # Keep the approved warm rose dye and carry over the directional locks.
    shift = rgb - base
    delta = .80*shift.mean(axis=1, keepdims=True) + .20*shift
    result[y, x] = np.rint((base + mix[:, None]*delta).clip(0, 255))
    return result
