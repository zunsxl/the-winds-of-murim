"""Rebake facial features on higher-density UVs from each person's own face.

Patch coordinates are measured against the native (unposed) surface. The
additional maps reuse the orientation of each source island, so the existing
tangent-space data still points in the correct direction.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import arch_focus, lid_focus, lip_focus, nose_focus, skin_focus
import brow_detail
import eye_detail
import skin_detail
import mouth_detail
import refine_form
import brows
import complexion
import locks
import cornea
import mouth
import whiskers
from figure import Figure, step
from finish import WORK, TEXTURES, face_sample, textures, raster, bytes_rgb
from roster import PEOPLE


# The orthographic stencil is in anatomical coordinates. The larger
# destination reduces loss from the second filter and foreshortened islands.
SIZE = 1024
ATLAS = 2048
WINDOW = .11
MARGIN = 13
OUT = WORK / 'faces'


def sample(source, x, y, order=1):
    """Interpolate in pixel coordinates at texel centres."""
    def channel(c):
        return map_coordinates(c, (y, x), order=order, mode='nearest', output=np.float32)
    if source.ndim == 2:
        return channel(source)
    return np.stack([channel(ch) for ch in source.transpose(2, 0, 1)], -1)


def fetch(image, uv):
    x, y = uv.T
    return sample(image, x * image.shape[1] - .5, (1 - y) * image.shape[0] - .5)


def projection(f, data, albedo, masks):
    """Orthographic frontal projection with a depth buffer for loose hair."""
    offset = (data['v'] - f.nose)[data['tri']]
    mid = offset.mean(axis=1)
    keep = (abs(mid[:, 0]) < .064) & (mid[:, 1] < .06) & (abs(mid[:, 2]) < .064)
    surface = offset[keep]
    uv = data['uv'][keep]
    xy = (surface[:, :, [0, 2]] * [1., -1.] / WINDOW + .5) * SIZE - .5
    depth = np.ones((SIZE, SIZE), dtype='f')
    coords = np.zeros((SIZE, SIZE, 2), 'f')
    for tri, row, col, weights in raster(xy, SIZE):
        d = (surface[tri, :, 1] * weights).sum(1)
        np.minimum.at(depth, (row, col), d)
        valid = d <= depth[row, col] + .000002
        coords[row[valid], col[valid]] = np.einsum(
            'ijk,ij->ik', uv[tri[valid]], weights[valid])
    empty = depth > .5
    if empty.any():
        src = distance_transform_edt(empty, return_distances=False, return_indices=True)
        coords[empty] = coords[tuple(src[:, empty])]
    flat = coords.reshape(-1, 2)
    rgb = fetch(np.asarray(albedo), flat).reshape(SIZE, SIZE, 3)
    skin = fetch(masks[:, :, :2], flat).sum(-1).reshape(SIZE, SIZE) / 255.
    return rgb, np.clip(skin, 0., 1.), depth


def definition(rgb, skin, wet):
    """Keep narrow feature transitions through projection and atlas sampling."""
    lum = rgb @ np.array([.27,.64,.09], dtype='f')
    fine = gaussian_filter(lum, .89)
    mid = gaussian_filter(lum, 2.54)
    broad = gaussian_filter(lum, 6.45)
    # Limit high-contrast edges separately from pigment and pore detail.
    edge = 10.*np.tanh((fine-mid)/8.) + 6.5*np.tanh((mid-broad)/10.)
    limit = step(12.,44.,lum)*step(243.,209.,lum)
    ramp = step(.29,.76,skin)*(.87-.42*wet)
    change = ramp*limit*(edge+.39*(lum-fine))
    rgb *= (1.+change/np.maximum(lum,30.))[...,None]
    np.clip(rgb,0.,255.,out=rgb)


def portrait(f, data, masks):
    i = f.p.i
    source, _, _ = textures(i)
    ref = face_sample(f, data, source)
    rgb, skin, depth = projection(f, data, source, masks)
    rgb, h, rough = complexion.refine(i, rgb, skin, ref)
    rgb, h, rough = skin_detail.refine(i, rgb, skin, h, rough)
    skin_focus.apply(i, rgb, h, rough, skin)
    nose_focus.apply(i, rgb, h, rough)
    rgb = brows.refine(i, rgb, ref)
    grid = (np.arange(SIZE, dtype='f') + .5) * (256. / SIZE)
    wet = np.zeros_like(h)
    rows = (grid > 35.) & (grid < 118.)
    x, y = np.meshgrid(grid, grid[rows])
    x, y = x.ravel(), y.ravel()
    eyes, tear = cornea.paint(i, rgb[rows].reshape(-1, 3), x, y, ref)
    eyes, tear, relief = eye_detail.refine(i, eyes, tear, x, y)
    rgb[rows] = eyes.reshape(-1, SIZE, 3)
    wet[rows] = tear.reshape(-1, SIZE)
    h[rows] *= 1. - wet[rows]
    h[rows] += relief.reshape(-1, SIZE)
    rgb, h, rough = brow_detail.refine(i, rgb, h, rough, wet)
    arch_focus.apply(i, rgb, h, rough, wet)
    lid_focus.apply(i, rgb, h, rough, wet)
    rows = (grid >= 116.) & (grid <= 238.)
    x, y = np.meshgrid(grid, grid[rows])
    lips = mouth.paint(i, rgb[rows].reshape(-1, 3), x.ravel(), y.ravel(), ref)
    rgb[rows] = lips.reshape(-1, SIZE, 3)
    mouth_detail.refine(i, rgb, h, rough)
    lip_focus.apply(i, rgb, h, rough)
    rgb = whiskers.refine(i, rgb, ref)
    definition(rgb, skin, wet)
    # Preserve the low-frequency muzzle volume on the mesh and keep skin
    # texture in the normal map. The second axis in the image points down.
    gy, gx = np.gradient(gaussian_filter(h, .64), f.p.height * WINDOW / SIZE)
    image = np.dstack((rgb, wet, rough, gx, -gy, depth))
    if not np.isfinite(image).all():
        raise ValueError('Invalid feature sample on ' + f.p.stem)
    bytes_rgb(rgb).save(OUT / f'{i:02d}.png')
    return image


def islands(uv):
    ids = np.unique(uv.reshape(-1, 2), axis=0, return_inverse=True)[1].reshape(-1, 3)
    edges = (ids.ravel(), np.roll(ids, -1, axis=1).ravel())
    graph = csr_matrix((np.ones(ids.size), edges), shape=(ids.max()+1,)*2)
    count, labels = connected_components(graph, directed=False)
    groups = labels[ids[:, 0]]
    return [np.where(groups == n)[0] for n in range(count)]


def arrange(uv):
    """Fit the islands into a new atlas, preserving orientation and scale."""
    parts = islands(uv)
    bounds = [(uv[g].min(axis=(0, 1)), uv[g].max(axis=(0, 1))) for g in parts]
    dims = np.array([hi - lo for lo, hi in bounds])
    best = None
    for order in (dims.max(axis=1), dims.prod(axis=1), dims[:, 1], dims[:, 0]):
        indices = np.argsort(-order)

        def place(factor):
            free = [(0, 0, SIZE, SIZE)]
            dest = np.zeros_like(uv)
            for n in indices:
                w, h = np.ceil(dims[n] * factor + 2*MARGIN).astype(int)
                options = [(min(a-w, b-h), max(a-w, b-h), x, y)
                           for x, y, a, b in free if w <= a and h <= b]
                if not options:
                    return
                _, _, x, y = min(options)
                group = parts[n]
                dest[group] = ((uv[group] - bounds[n][0])*factor + [x+MARGIN, y+MARGIN]) / SIZE
                # Keep maximal axis-aligned rectangles in the unused area.
                bins = []
                for u, v, a, b in free:
                    if u >= x+w or v >= y+h or u+a <= x or v+b <= y:
                        bins.append((u,v,a,b))
                        continue
                    if u < x:
                        bins.append((u,v,x-u,b))
                    if v < y:
                        bins.append((u,v,a,y-v))
                    if x+w < u+a:
                        bins.append((x+w,v,u+a-x-w,b))
                    if y+h < v+b:
                        bins.append((u,y+h,a,v+b-y-h))
                free = [(u,v,a,b) for u,v,a,b in set(bins) if not any(
                    l <= u and k <= v and l+c >= u+a and k+d >= v+b and c*d > a*b
                    for l,k,c,d in bins)]
            return dest

        low, high = 0., SIZE / dims.max()
        for _ in range(13):
            factor = .5 * (low + high)
            dest = place(factor)
            if dest is None:
                high = factor
            else:
                low = factor
                if best is None or factor > best[0]:
                    best = (factor, dest)
    if best is None:
        raise ValueError('No space in facial atlas')
    return best


def chart(f, hands):
    v = hands['v'] - f.nose
    tri = hands['tri']
    x, y, z = v[tri].mean(axis=1).T
    keep = ((x / .047)**2 + (z / .049)**2 < 1.) & (y < .044)
    if f.p.i == 8:
        # The cook's high brows cross the old feathered boundary. Extend
        # their patch above the last hairs, well below the edge of his cap.
        keep |= (abs(x) < .044) & (y < .044) & (z > .022) & (z < .0545)
    face = tri[keep]
    orig = hands['uv'][keep]
    # The seam test excludes boundaries between adjacent UV islands.
    edges = np.sort(np.vstack([face[:, [i,(i+1)%3]] for i in range(3)]), axis=1)
    pairs, total = np.unique(edges, axis=0, return_counts=True)
    boundary = np.unique(pairs[total == 1])
    dist = cKDTree(v[boundary]).query(v[np.unique(face)])[0]
    fade = np.zeros(len(v), dtype='f')
    fade[np.unique(face)] = step(.0015, .0095, dist)
    factor, new_uv = arrange(orig)
    return np.where(keep)[0], v[face], orig, new_uv, fade[face], factor


def tangent_frame(points, uv):
    a = points[:, 1] - points[:, 0]
    b = points[:, 2] - points[:, 0]
    u = uv[:, 1] - uv[:, 0]
    v = uv[:, 2] - uv[:, 0]
    sign = np.sign(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])[:, None]
    def unit(vec):
        return vec / np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 1.e-12)
    t = unit(a * v[:, 1:2] - b * u[:, 1:2]) * sign
    bitangent = np.cross(unit(np.cross(a, b)), t) * sign
    return t[:, [0, 2]], bitangent[:, [0, 2]]


def source_relief(i, x, y, weight):
    """Attenuate baked shadows from misregistered eyelid and mouth folds.

    Keep shallow detail on either side of each feature. Apply before the
    new physical relief, in the same projection used to register the lids.
    """
    orbital = np.zeros_like(x)
    for left, top, right, bottom in cornea.LANDMARKS[i][:2]:
        center = top + (bottom - top) * np.clip((x-left)/(right-left), 0., 1.)
        edge = np.maximum(left-x, x-right)
        orbital = np.maximum(orbital, step(11., 0., edge) * step(21., 8., abs(y-center)))
    left, right, line, upper, lower, _ = mouth.LIPS[i]
    d = y - mouth.contact(line, (x-left)/(right-left))
    lip = step(10., 0., np.maximum(left-x, x-right))
    lip *= step(-upper-9., -upper+1., d)*step(lower+9., lower-1., d)
    return (1. - weight * np.maximum(.76*orbital, .80*lip))[:,None]


def bake(i):
    p = PEOPLE[i-1]
    data = dict(np.load(WORK / f'fit_{i:02d}.npz'))
    f = Figure(p, data['v'])
    folder = TEXTURES / p.key
    base = {}
    for tag in ('D', 'N', 'ORM', 'MSK'):
        with Image.open(folder / f'T_SJ_{p.key}_{tag}.png') as image:
            base[tag] = np.array(image)
    # Project onto the same cap used in the delivered mesh so the underside
    # of folded lids cannot pick up duplicate irises or broken highlights.
    cap = refine_form.eyes(f, data['tri'], cornea.refine(f, data['e']))
    above = f.v[:,2] > f.nose[2]
    data['v'] = np.where(above[:,None], cap, f.v)
    detail = portrait(f, data, base['MSK'])
    hands = dict(np.load(WORK / f'hands_{i:02d}.npz'))
    strength = locks.retouch(i, f, hands, base)
    if i in (21, 23):
        import fringe_patch
        strength = fringe_patch.retouch(i, f, hands, base, strength)
    if i == 19:
        import pot_beard
        pot_beard.retouch(f,hands,base)
    import hair_surface, hairline
    strands = hair_surface.refine(i, f, hands, base)
    fine = hairline.retouch(i, f, hands, base)
    if strength is not None or strands or fine:
        for tag, raw in base.items():
            Image.fromarray(raw).save(folder / f'T_SJ_{p.key}_{tag}.png', compress_level=4)
    keep = hands['original']
    hands['v'][:len(keep)] += data['v'][keep] - f.v[keep]
    indices, points, orig, uv, feather, factor = chart(f, hands)
    factor *= ATLAS / SIZE
    if strength is not None:
        protection = strength[hands['tri'][indices]]
    t, b = tangent_frame(points, orig)
    updated = {k: np.zeros((ATLAS,ATLAS,3), 'f') for k in base}
    filled = np.zeros((ATLAS,ATLAS),bool)
    tris = uv * [ATLAS, -ATLAS] + [-.5, ATLAS - .5]
    for j, r, c, w in raster(tris, ATLAS):
        at = np.einsum('ijk,ij->ik', points[j], w)
        samples = np.einsum('ijk,ij->ik', orig[j], w)
        x = (at[:, 0] / WINDOW + .5) * SIZE - .5
        y = (.5 - at[:, 2] / WINDOW) * SIZE - .5
        detail_at = sample(detail, x, y)
        rgb, wet, rough = detail_at[:,:3], detail_at[:,3], detail_at[:,4]
        dh, depth = detail_at[:,5:7], detail_at[:,7]
        error = np.abs(at[:,1] - depth)
        # A filtered depth straddling a steep crease can miss both sides
        # of a lid. Use only real samples on the same surface within 1 px.
        if i in (3, 8, 11, 24):
            crease = ((error > .0008) & (y > .19*SIZE) & (y < .43*SIZE)
                      & (x > .17*SIZE) & (x < .83*SIZE))
            u = np.rint(x[crease]).astype(int)
            v = np.rint(y[crease]).astype(int)
            for a in (-1, 0, 1):
                for c0 in (-1, 0, 1):
                    sample_z = detail[v + a, u + c0, 7]
                    error[crease] = np.minimum(error[crease], abs(at[crease, 1] - sample_z))
        weight = (feather[j] * w).sum(1) * step(.0045, .0008, error)
        if strength is not None:
            weight *= 1. - (protection[j] * w).sum(1)
        prev = {tag: fetch(raw, samples) for tag, raw in base.items()}
        # Translate the frontal height derivative into the original
        # tangent frame, retaining real folds at the edges of the patch.
        g = np.column_stack(((dh*t[j]).sum(axis=1), (dh*b[j]).sum(axis=1)))
        filtered = prev['N'] / 127.5 - 1.
        filtered[:, :2] *= 1. - weight[:, None] * (.234 + .766 * wet[:, None])
        filtered[:, :2] *= mouth.normal_weight(i, (x + .5) * 256. / SIZE, (y + .5) * 256. / SIZE)
        filtered[:, :2] *= source_relief(i, (x + .5)*256./SIZE, (y + .5)*256./SIZE, weight)
        filtered[:, :2] -= g * weight[:, None]
        filtered /= np.maximum(np.linalg.norm(filtered, axis=1, keepdims=True), .001)
        prev['N'] = 127.5 * (filtered + 1.)
        prev['D'] += weight[:,None] * (rgb - prev['D'])
        covered = np.clip((prev['MSK'][:,0] + prev['MSK'][:,1]) / 255., 0., 1.)
        prev['MSK'][:,0] += weight * (covered * (1. - wet) * 255. - prev['MSK'][:,0])
        prev['MSK'][:,1] += weight * (wet * 255. - prev['MSK'][:,1])
        old_r = prev['ORM'][:,1] / 255.
        skin_r = (.537 + .27 * (old_r - .54)) * covered + (1.-covered)*old_r
        target = (skin_r + rough) * (1. - wet) + .184 * wet
        prev['ORM'][:,1] += weight * (np.clip(target, .13, .9) * 255. - prev['ORM'][:,1])
        for tag in base:
            updated[tag][r,c] = prev[tag]
        filled[r,c] = True
    if filled.mean() < .14 or not np.isfinite(uv).all():
        raise ValueError('Underfilled facial atlas ' + p.stem)
    # Nearest-edge dilation keeps unrelated colour out of the UV borders.
    nearest = distance_transform_edt(~filled, return_distances=False, return_indices=True)
    for tag, pixels in updated.items():
        if not np.isfinite(pixels).all():
            raise ValueError(f'Nonfinite {tag} on {p.stem}')
        pixels = pixels[tuple(nearest)]
        image = bytes_rgb(pixels)
        if tag == 'MSK':
            # glTF KHR_materials_specular reads the strength from linear alpha.
            image.putalpha(bytes_rgb(255. - pixels[:,:,1] * (.358 / .303)))
        image.save(folder / f'T_SJ_{p.key}_Face_{tag}.png', compress_level=4)
    np.savez(WORK / f'face_{i:02d}.npz', indices=indices, uv=uv, original=orig,
             density=factor/base['D'].shape[0], coverage=filled.mean(), resolution=ATLAS)
    print('FACE', p.stem, len(indices), 'triangles', round(factor/base['D'].shape[0],2),
          'times source density,', round(100*filled.mean(),1), 'percent coverage', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ids', type=int, nargs='*', default=list(range(1,25)))
    ap.add_argument('--workers', type=int, default=2)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.workers == 1:
        for i in args.ids:
            bake(i)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(bake, args.ids))


if __name__ == '__main__':
    main()
