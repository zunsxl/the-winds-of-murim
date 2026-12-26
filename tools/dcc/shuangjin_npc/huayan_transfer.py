"""CPU-only registration study for Hua Yan's 8K Tripo base colour.

Requires the already decoded Z-up upscale.npz alongside upscale.glb. Outputs
only diagnostic upright face crops under Saved/ShuangjinNPC/huayan/transfer.
Never replaces an atlas. Run with system Python, NumPy, Pillow and SciPy.
"""
import io
import json
import struct

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

from finish import raster
from huayan_portrait import BOX, SIZE, WORK, face_charts, smooth

OUT = WORK / 'transfer'


def source_colour():
    glb = (WORK / 'upscale.glb').read_bytes()
    size = struct.unpack_from('<I', glb, 12)[0]
    doc = json.loads(glb[20:20 + size])
    key = doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']
    image = doc['images'][doc['textures'][key]['source']]
    view = doc['bufferViews'][image['bufferView']]
    offset = 28 + size + view.get('byteOffset', 0)
    im = Image.open(io.BytesIO(glb[offset:offset + view['byteLength']]))
    if im.size != (8192, 8192):
        raise ValueError(im.size)
    return np.asarray(im.convert('L'))


def unit(v):
    return v / np.maximum(1.e-14, np.linalg.norm(v, axis=-1, keepdims=True))


def vertex_normals(v, tri):
    a, b, c = v[tri].transpose(1, 0, 2)
    area = np.cross(b - a, c - a)
    result = np.zeros_like(v)
    for indices in tri.T:
        np.add.at(result, indices, area)
    return unit(result)


def target_points(normals=False):
    data = np.load(WORK / 'body.npz')
    pts = data['v'][data['tri']]
    c = pts.mean(1)
    # Only skin triangles on the principal face island.
    use = (data['mat'] == 0) & (c[:, 2] > 1.38) & (c[:, 1] < -.055)
    uv = data['uv'] * [4096., -4096.] + [-.5, 4095.5]
    chart = np.stack((uv[..., 1] - BOX[1], BOX[2] - 1 - uv[..., 0]), axis=-1)
    use &= ((chart > 0) & (chart < SIZE)).all(axis=(1, 2))
    xyz = np.zeros((SIZE, SIZE, 3))
    tri = pts[use]
    if normals:
        vn = vertex_normals(data['v'], data['tri'])[data['tri'][use]]
        field = np.zeros_like(xyz)
    for j, row, col, weights in raster(chart[use], SIZE):
        xyz[row, col] = np.einsum('ij,ijk->ik', weights, tri[j])
        if normals:
            field[row, col] = np.einsum('ij,ijk->ik', weights, vn[j])
    if normals:
        return xyz, unit(field)
    return xyz


def register(xyz, normals=False):
    """Cast an orthographic ray through each clean texel's actual position.

    Keep the surface hit closest to the clean depth, avoiding overlying
    jewelry/hair. Candidate misses are discarded rather than hole-filled.
    """
    src = np.load(WORK / 'upscale.npz')
    # Original is normalized to unit height, centered horizontally, feet at zero.
    vertices = src['v'].astype('d') * 1.68
    tri = vertices[src['tri']]
    c = tri.mean(1)
    take = (c[:, 2] > 1.37) & (c[:, 1] < -.045) & (abs(c[:, 0]) < .082)
    tree = cKDTree(c[take])
    uv = src['uv'][take] * [8192., -8192.] + [-.5, 8191.5]
    tri = tri[take]
    a, b, d = tri[:, 0], tri[:, 1], tri[:, 2]
    e, f = b - a, d - a
    det = e[:, 0]*f[:, 2] - e[:, 2]*f[:, 0]
    det[abs(det) < 1.e-12] = np.nan
    row, col = np.nonzero(xyz[..., 2])
    coords = np.zeros((*xyz.shape[:2], 2), 'f')
    distance = np.full(xyz.shape[:2], np.inf, 'f')
    if normals:
        vn = vertex_normals(vertices, src['tri'])[src['tri'][take]]
        field = np.zeros_like(xyz)
    for start in range(0, len(row), 8192):
        sl = slice(start, start + 8192)
        y, x = row[sl], col[sl]
        point = xyz[y, x]
        idx = tree.query(point, k=20)[1]
        px = point[:, 0, None] - a[idx, 0]
        pz = point[:, 2, None] - a[idx, 2]
        u = (px*f[idx, 2] - pz*f[idx, 0])/det[idx]
        v = (pz*e[idx, 0] - px*e[idx, 2])/det[idx]
        hit = (u >= 0) & (v >= 0) & (u + v <= 1)
        dz = abs(a[idx, 1] + e[idx, 1]*u + f[idx, 1]*v - point[:, 1, None])
        score = np.where(hit, dz, np.inf)
        i = np.arange(len(y)), score.argmin(1)
        distance[y, x] = score[i]
        weights = np.stack((1 - u[i] - v[i], u[i], v[i]), axis=1)
        coords[y, x] = np.einsum('ij,ijk->ik', weights, uv[idx[i]])
        if normals:
            field[y, x] = np.einsum('ij,ijk->ik', weights, vn[idx[i]])
    if normals:
        field[~np.isfinite(distance)] = 0
        return unit(field), distance
    coords[~np.isfinite(distance)] = 0
    return coords, distance


def mask_for_skin(rgb, coord, distance):
    _, _, protect = face_charts()
    protected = np.rot90(protect[BOX[1]:BOX[3], BOX[0]:BOX[2]])
    valid = (distance < .0012) & ~protected
    # Find both source and destination UV seams, rejecting stretched texels.
    for axis in (0, 1):
        split = np.linalg.norm(coord - np.roll(coord, 1, axis), axis=2) > 3.
        valid &= ~(split | np.roll(split, -1, axis))
    feather = smooth(9., 24., distance_transform_edt(valid))
    y, x = np.indices(distance.shape, dtype='f')

    def oval(cx, cy, rx, ry):
        return np.hypot((x - cx)/rx, (y - cy)/ry)

    face = smooth(1., .84, oval(513, 412, 380, 448)) * smooth(159., 210., y)
    for cx in (284, 739):
        face *= smooth(1., 1.27, oval(cx, 221, 164, 100))
    face *= smooth(1., 1.25, oval(513, 637, 197, 94))
    face *= smooth(1., 1.35, oval(512, 486, 113, 66))
    face *= smooth(150., 188., rgb[..., 0])
    return face * feather * smooth(.0012, .00045, distance)


def save(name, data):
    Image.fromarray(data.round().clip(0, 255).astype('uint8')).save(OUT / (name + '.png'))


def assess_normals():
    """Review true smooth-shaded surface normals without differentiating facets."""
    OUT.mkdir(exist_ok=True)
    xyz, base = target_points(normals=True)
    higher, distance = register(xyz, normals=True)
    _, _, protected = face_charts()
    blocked = np.rot90(protected[BOX[1]:BOX[3], BOX[0]:BOX[2]])
    good = (distance < .00055) & ~blocked & (higher[..., 1] < -.38)
    good &= (base[..., 1] < -.38)
    safe = distance_transform_edt(good) > 8
    delta = higher - base
    delta[~good] = 0

    def blur(sigma):
        support = gaussian_filter(good.astype('f'), sigma)
        return gaussian_filter(delta, (sigma, sigma, 0)) / support.clip(.1)[..., None]

    # Suppress individual mesh edges and avoid transferring broad changes
    # in expression. Keep the residual around the width of a facial crease.
    detail = blur(4.) - blur(17.)
    raw_angle = np.degrees(np.linalg.norm(delta, axis=-1))
    clean_angle = np.degrees(np.linalg.norm(detail, axis=-1))
    light = unit(np.array([-.72, -.58, .33]))
    rows = []
    for name, cx, cy, w, h in [('lid', 289, 220, 172, 90),
                               ('cheek', 277, 417, 172, 90),
                               ('lips', 514, 641, 172, 90)]:
        r = np.s_[cy-h:cy+h, cx-w:cx+w]
        keep = safe[r]
        print(name, 'usable %', round(100*keep.mean(), 1),
              'depth µm', np.quantile(distance[r][keep]*1.e6, [.5, .95]),
              'normal delta degrees', np.quantile(raw_angle[r][keep], [.5, .95]),
              'filtered degrees', np.quantile(clean_angle[r][keep], [.5, .95]))
        fields = [36. + 200.*(base[r] @ light), 36. + 200.*(higher[r] @ light),
                  128. + 1350.*(delta[r] @ light), 128. + 1350.*(detail[r] @ light)]
        rows.append(np.hstack([np.where(good[r], a, 0.) for a in fields]))
    save('normal_study', np.vstack(rows))


def main():
    OUT.mkdir(exist_ok=True)
    with Image.open(WORK / 'face/T_HuaYan_Body_D.png') as image:
        rgb = np.array(image.crop(BOX).transpose(Image.Transpose.ROTATE_90), dtype='f')
    coords, dist = register(target_points())
    src = map_coordinates(source_colour(), coords[..., ::-1].transpose(2, 0, 1),
                          output='f', order=1, mode='nearest')
    src[dist > .0012] = 0
    mask = mask_for_skin(rgb, coords, dist)
    # Grayscale only. Suppress low frequencies, JPEG ringing and excessive edges.
    detail = gaussian_filter(src, .67) - gaussian_filter(src, 3.)
    delta = mask * 2.5 * np.tanh(.6 * detail / 2.5)
    result = rgb + delta[..., None]
    save('sampled', src)
    save('mask', mask * 255)
    save('detail', 128 + delta * 45)
    save('candidate', result)
    save('before_after', np.concatenate((rgb, result), axis=1))
    m = mask > .9
    base = rgb @ np.array([.299, .587, .114], 'f')
    baseline = gaussian_filter(base, .67) - gaussian_filter(base, 3.)
    area = np.linalg.det(np.stack(np.gradient(coords, axis=(0, 1)), axis=2))
    print('Full-strength skin pixels', m.sum(), 'changed pixels', (abs(delta) >= .5).sum())
    print('Depth discrepancy mm', np.quantile(dist[m]*1000, [.5, .9, .99]))
    print('Source texels per clean texel (area)', np.quantile(abs(area[m]), [.1, .5, .9]))
    print('Band RMS transferred/source vs face', detail[m].std(), baseline[m].std())


if __name__ == '__main__':
    import sys
    if '--normals' in sys.argv:
        assess_normals()
    else:
        main()
