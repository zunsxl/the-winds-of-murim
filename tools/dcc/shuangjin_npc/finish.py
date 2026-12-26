"""Local atlas finishing. Uses Python 3, NumPy and Pillow, outside Blender."""
import argparse
import io
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from figure import Figure, step
from roster import PEOPLE
from surfaces import TEXTURES

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / 'Saved' / 'ShuangjinNPC'
CAST = tuple(range(1, 25))


def textures(i):
    blob = (WORK / 'tripo' / f'sj{i:02d}v{PEOPLE[i - 1].version}.glb').read_bytes()
    n = struct.unpack_from('<I', blob, 12)[0]
    meta = json.loads(blob[20:20 + n])
    images = {}
    for ref in meta['images']:
        b = meta['bufferViews'][ref['bufferView']]
        offset = 28 + n + b.get('byteOffset', 0)
        image = Image.open(io.BytesIO(blob[offset:offset + b['byteLength']])).convert('RGB')
        images[ref['name'].partition('_')[0]] = image
    return images['Color'], images['ORM'], images['NormalGL']


def raster(points, size):
    """Yield texels with barycentric weights on a collection of small triangles.

    Traverse local pixel rectangles rather than allocating a full image per
    triangle. Duplicate edge samples are resolved by the caller.
    """
    low = np.maximum(0, np.ceil(points.min(axis=1)).astype(np.int32))
    high = np.minimum(size - 1, np.floor(points.max(axis=1)).astype(np.int32))
    span = np.maximum(high - low + 1, 0)
    area = span[:, 0] * span[:, 1]
    indices = np.flatnonzero(area)
    cuts = np.cumsum(area[indices]) // 350000
    for batch in np.split(indices, np.where(np.diff(cuts))[0] + 1):
        if len(batch) == 0:
            continue
        count = area[batch]
        j = np.repeat(batch, count)
        ix = np.arange(len(j)) - np.repeat(np.cumsum(count) - count, count)
        col = low[j, 0] + ix % span[j, 0]
        row = low[j, 1] + ix // span[j, 0]
        a, b, c = points[:, 0], points[:, 1], points[:, 2]
        x, y = (b - a).T
        u, v = (c - a).T
        det = x * v - y * u
        dx, dy = col - a[j, 0], row - a[j, 1]
        k = np.where(np.abs(det[j]) > 1e-8, det[j], np.nan)
        t = (dx * v[j] - dy * u[j]) / k
        q = (dy * x[j] - dx * y[j]) / k
        hits = (t >= -.00001) & (q >= -.00001) & (t + q <= 1.00001)
        yield j[hits], row[hits], col[hits], np.stack((1 - t - q, t, q), axis=1)[hits]


def face_sample(f, data, diffuse, size=256):
    """Front projection on a calibrated patch around the bridge of the nose."""
    origin = f.nose
    v = (data['v'] - origin)[data['tri']]
    keep = (np.max(abs(v[:, :, 0]), axis=1) < .068) & (np.max(abs(v[:, :, 2]), axis=1) < .068)
    keep &= (v[:, :, 1].mean(1) < .06)
    pts, uv = v[keep], data['uv'][keep]
    xy = pts[:, :, [0, 2]] * np.array([1., -1.]) * (size / .11) + size * .5
    rgb = np.asarray(diffuse)
    depth = np.ones((size, size), 'f')
    patch = np.full((size, size, 3), 106, dtype='uint8')
    for j, y, x, w in raster(xy, size):
        d = (pts[j, :, 1] * w).sum(1)
        np.minimum.at(depth, (y, x), d)
        ok = d <= depth[y, x] + .000003
        u, v = np.einsum('ijk,ij->ik', uv[j[ok]], w[ok]).T
        ix = np.clip((u * diffuse.width).astype('i'), 0, diffuse.width - 1)
        iy = np.clip(((1. - v) * diffuse.height).astype('i'), 0, diffuse.height - 1)
        patch[y[ok], x[ok]] = rgb[iy, ix]
    return patch


def region_masks(f, data, size=1024):
    v = data['v'][data['tri']].mean(axis=1)
    origin = f.nose
    x, y, z = v.T
    face = step(.061, .044, abs(x - origin[0])) * step(.067, .046, y - origin[1])
    face *= step(origin[2] - .103, origin[2] - .04, z) * step(origin[2] + .056, origin[2] + .031, z)
    hair = step(origin[2] - .061, origin[2] + .014, z)
    hand = np.zeros_like(x)
    for side in (1, -1):
        sh, el, wr, tip = f.arms[side]
        hand = np.maximum(hand, step(.68, .984, (x - sh[0]) / (wr[0] - sh[0])))
    hand *= step(.435, .55, z) * step(.837, .803, z)
    cloth = (1. - hand) * (1. - step(f.p.shoulder, origin[2] - .015, z))
    hem = step(.337, .019, z)
    # Rasterize semantic areas at low frequency. Smooth transitions avoid a
    # hard boundary between the temples, ear, beard and collar.
    regions = np.stack((np.maximum(face, hand), hair, cloth, hem), axis=-1)
    image = Image.new('RGBA', (size, size))
    draw = ImageDraw.Draw(image)
    coords = (data['uv'] * [size, -size] + [0., size]).reshape(-1, 6)
    colours = (regions * 255).astype(np.uint8)
    for tri, ink in zip(coords.astype('i').tolist(), colours.tolist()):
        draw.polygon(tri, fill=tuple(ink))
    return image.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.35))


def bytes_rgb(data):
    return Image.fromarray(np.clip(np.rint(data), 0, 255).astype('uint8'))


def paint_eyes(f, data, base, reference):
    from cornea import paint
    size = base.width
    diffuse = np.array(base)
    wet = np.zeros((size, size), dtype='uint8')
    xyz = data['v'][data['tri']] - f.nose
    centre = xyz.mean(axis=1)
    near = (np.abs(centre[:, 0]) < .049) & (centre[:, 1] < .038)
    near &= (centre[:, 2] > -.003) & (centre[:, 2] < .049)
    uv = data['uv'][near] * [size, -size] + [-.5, size - .5]
    patch = xyz[near][:, :, [0, 2]] * np.array([1., -1.]) * (256 / .11) + 128.
    for j, row, col, w in raster(uv, size):
        x, y = np.einsum('ijk,ij->ik', patch[j], w).T
        original = diffuse[row, col]
        painted, lens = paint(f.p.i, original, x, y, reference)
        diffuse[row, col] = np.rint(painted).astype('uint8')
        wet[row, col] = np.rint(lens * 255).astype('uint8')
    return Image.fromarray(diffuse), Image.fromarray(wet)


def shade_locks(person, data, diffuse):
    """Reduce pale baking streaks in the ponytail, knots and temple locks."""
    i = person.i
    if i not in (2, 7, 20, 22, 23):
        return diffuse
    x, y, z = data['v'][data['tri']].mean(axis=1).T
    if i == 2:
        patch = (abs(x - .021) < .037) & (y > .039) & (z > .756) & (z < .896)
        gain = .328
    elif i == 7:
        patch = ((abs(x) > .023) & (abs(x) < .069) & (abs(y + .026) < .064) &
                 (z > .83) & (z < .935)) | ((z > .946) & (y > .018))
        gain = .232
    elif i == 20:
        patch = z > .935
        gain = .251
    elif i == 22:
        patch = (z > .768) & (z < .967) & (y > .012) & (abs(x) < .069)
        gain = .577
    else:
        patch = (z > .848) & (y > .011) & (abs(x) < .067)
        gain = .347
    img = Image.new('L', diffuse.size)
    brush = ImageDraw.Draw(img)
    uv = data['uv'][patch] * [diffuse.width, -diffuse.height] + [0, diffuse.height]
    for tri in uv.reshape(-1, 6).astype('i').tolist():
        brush.polygon(tri, fill=255)
    img = img.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.18))
    rgb = np.array(diffuse)
    yy, xx = np.where(np.asarray(img) > 0)
    array = rgb[yy, xx].astype('f')
    neutral = step(44., 17., np.ptp(array, axis=1))
    shade = neutral * np.asarray(img)[yy, xx] / 255.
    value = array.mean(axis=1)
    base = (11. + gain * value)[:, None] * np.array([1.039, .988, .96])
    rgb[yy, xx] = np.rint(array * (1. - shade[:, None]) + base * shade[:, None])
    return Image.fromarray(rgb)


def finish(i):
    p = PEOPLE[i - 1]
    data = np.load(WORK / f'fit_{i:02d}.npz')
    f = Figure(p, data['v'])
    diffuse, orm, tangent = textures(i)
    diffuse = shade_locks(p, data, diffuse)
    reference = face_sample(f, data, diffuse)
    folder = TEXTURES / p.key
    folder.mkdir(parents=True, exist_ok=True)
    name = 'T_SJ_' + p.key + '_'
    rng = np.random.default_rng(235711 * i)
    size = (2048, 2048)
    ao = Image.fromarray(np.load(WORK / f'ao_{i:02d}.npy')).filter(ImageFilter.GaussianBlur(1.46))
    ao = np.asarray(ao, dtype='f') / 255.
    fields = region_masks(f, data)
    # Avoid alpha premultiplication when resizing the four independent masks.
    exposed, hair, cloth, hem = [np.asarray(c.resize(size), dtype='f') / 255. for c in fields.split()]
    albedo = diffuse.resize(size, Image.Resampling.LANCZOS)
    r, g, b = np.asarray(albedo, dtype='f').transpose(2, 0, 1)
    lum = .272 * r + .635 * g + .093 * b
    skin = exposed * step(2., 23., r - b) * step(19., 81., lum)
    skin *= step(-11., 9., r - g) * step(-20., 5., g - b)
    hair = hair * (1. - skin) * step(111., 35., lum)
    cloth *= (1. - skin) * (1. - hair)
    fabric = cloth * (1. - step(166., 248., lum) * .34)
    variation = rng.standard_normal(size, dtype='f')
    thread = np.tile(np.asarray(Image.open(TEXTURES / 'T_SJ_Ramie_D.png'), dtype='f')[:, :, 0],
                     (4, 4))
    # Break up smooth surfaces without introducing colour grit on the skin.
    fiber = (thread - 227.) / 13.
    detail = variation * (1.21 * skin + .71 * cloth + .68 * hair) + 1.64 * fiber * fabric
    # The silt line follows the actual hem and tapers up the shins.
    patina = hem * (.7 + .3 * step(32., 156., lum))
    dye = .904 if i in (5, 7, 8, 13, 17, 18, 19, 21, 23) else .968
    if i == 24:
        dye = .927
    # Retain source texel density for the albedo. Use 2k for scalar data.
    def at_source(values):
        if diffuse.size == size:
            return values
        return np.asarray(Image.fromarray(values.astype('f')).resize(diffuse.size, Image.Resampling.BILINEAR))
    scalar = at_source(1. + .053 * skin * (1. - step(80., 190., lum)) -
                       .039 * patina + .015 * hair - .009 * cloth)
    grain = at_source(detail)
    diffuse = diffuse.filter(ImageFilter.UnsharpMask(radius=1.25, percent=63, threshold=2))
    diffuse = diffuse.filter(ImageFilter.UnsharpMask(radius=3.36, percent=13, threshold=5))
    mid = diffuse.convert('L')
    diffuse = Image.blend(Image.merge('RGB', [mid] * 3), diffuse, dye)
    diffuse = Image.merge('RGB', [bytes_rgb((np.asarray(ch, dtype='f') + grain) * scalar)
                                  for ch in diffuse.split()])
    del scalar, grain
    if i == 6:
        # Ease the red cast on the fish seller's face and hands under his hat.
        opacity = bytes_rgb(57. * at_source(skin)).convert('L')
        light = diffuse.convert('L')
        neutral = Image.merge('RGB', (light, light, light))
        diffuse = Image.composite(neutral, diffuse, opacity)
    diffuse, wet = paint_eyes(f, data, diffuse, reference)
    diffuse.save(folder / (name + 'D.png'), compress_level=3)
    spec = np.asarray(wet.resize(size), dtype='f') / 255.
    rough = np.asarray(orm.resize(size), dtype='f')[:, :, 1] / 255.
    metal = np.asarray(orm.resize(size), dtype='f')[:, :, 2] / 255.
    # Silk, iron, lacquer and bare skin respond differently to the same light.
    garment = {5:.559, 10:.66, 11:.545, 12:.544, 13:.629, 21:.667, 24:.532}.get(i, .741)
    rough = (.627 * rough + .373 * garment) * (1. - skin) + skin * (.48 + .105 * rough)
    rough += hair * (.609 - rough) - .062 * patina + .024 * variation + .019 * fabric * fiber
    rough = np.clip(rough, .255, .92) * (1. - spec) + spec * .344
    metal = step(.32 if i in (11, 24) else .48, .89, metal) * (1. - skin) * (1. - hair)
    orm_out = np.stack((.262 + .738 * ao, rough, metal), axis=2)
    bytes_rgb(255. * orm_out).save(folder / (name + 'ORM.png'), compress_level=3)
    # Keep the skin and cornea masks separate for local SSS and specular adjustments.
    bytes_rgb(255. * np.stack((skin * (1. - spec), spec, hair), axis=2)).save(
        folder / (name + 'MSK.png'), compress_level=3)
    n = np.asarray(tangent.resize(size, Image.Resampling.LANCZOS), dtype='f') / 127.5 - 1.
    nx, ny, nz = n.transpose(2, 0, 1)
    weave = np.tile(np.asarray(Image.open(TEXTURES / 'T_SJ_Ramie_N.png'), dtype='f') / 127.5 - 1.,
                    (4, 4, 1))
    dy, dx = np.gradient(variation * (.029 * skin + .021 * hair + .012 * fabric))
    nx += .271 * fabric * weave[:, :, 0] - dx
    ny += .271 * fabric * weave[:, :, 1] + dy
    n[:, :, :2] *= (1. - .64 * spec)[:, :, None]
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), .0001)
    bytes_rgb((n + 1.) * 127.5).save(folder / (name + 'N.png'), compress_level=3)
    # Retain an unmodified input set for the local palm and finger pass.
    from shutil import copy2
    base = WORK / 'base_maps' / p.key
    base.mkdir(parents=True, exist_ok=True)
    for suffix in ('D', 'ORM', 'N', 'MSK'):
        copy2(folder / (name + suffix + '.png'), base / (name + suffix + '.png'))
    print(p.stem, diffuse.size[0], 'atlas and masks complete', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('ids', nargs='*', type=int, default=CAST)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    if args.workers == 1:
        for i in args.ids:
            finish(i)
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(finish, args.ids))


if __name__ == '__main__':
    main()
