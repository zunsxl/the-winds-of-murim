"""The body atlas in 3D: which point of the bind mesh each texel paints. Python 3.12.

Also draws flat orthographic pictures of any map, which is how the hand-placed
corrections in cast/<NN>/surface.json are read off:

    python -B surface_atlas.py --ids 24 [--map D] [--folder flat] [--first]
"""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree

import core
from finish import raster

MESHES = core.WORK / 'surface' / 'mesh'
VIEWS = {'front': ((1, 0, 0), (0, -1, 0)), 'back': ((-1, 0, 0), (0, 1, 0)),
         'left': ((0, 1, 0), (1, 0, 0)), 'right': ((0, -1, 0), (-1, 0, 0))}


class Mesh:
    """The bind mesh. Left is the wearer's left, +X."""

    def __init__(self, i):
        path = MESHES / f'{i:02d}.npz'
        if not path.is_file():
            subprocess.run([sys.executable, '-B', str(core.HERE / 'slot.py'), 'blender', 'surface_mesh.py',
                            '--', '--ids', str(i)], check=True, stdout=subprocess.DEVNULL)
        with np.load(path) as data:
            self.__dict__.update({k: data[k] for k in data.files})
        self.p = core.person(i)
        self.body = self.slot == 0
        self.joint = {str(n): (h, t) for n, h, t in zip(self.bones, self.head, self.tail)}
        self.limb = np.array([str(self.groups[g]) if g >= 0 else '' for g in self.top])


class Atlas:
    """Covered texels of the body map as flat arrays, in row order. Slot 1 is the face map."""

    def __init__(self, mesh, size, slot=0):
        self.mesh, self.size = mesh, size
        ids = np.flatnonzero(mesh.slot == slot)
        points = mesh.uv[ids] * [size, -size] + [-.5, size - .5]
        owner = np.full(size * size, -1, 'i')
        bary = np.zeros((size * size, 3), 'f')
        for j, row, col, w in raster(points, size):
            k = row * size + col
            owner[k], bary[k] = j, w
        self.texel = np.flatnonzero(owner >= 0)
        self.tri = ids[owner[self.texel]]
        self.w = bary[self.texel]
        self.row, self.col = np.divmod(self.texel, size)
        self.at = np.full(size * size, -1, 'i')
        self.at[self.texel] = np.arange(len(self.texel))
        self.P = self.blend(mesh.v[mesh.tri]).astype('f')
        n = self.blend(mesh.normal)
        self.N = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)).astype('f')
        # Millimetres of cloth under one texel, per triangle.
        a, b, c = np.moveaxis(mesh.v[mesh.tri], 1, 0)
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        u, v, w = np.moveaxis(mesh.uv, 1, 0)
        s, t = v - u, w - u
        flat = abs(s[:, 0] * t[:, 1] - s[:, 1] * t[:, 0]) * size * size
        self.mm = (1000. * np.sqrt(area / np.maximum(flat, 1e-12)))[self.tri].astype('f')

    def blend(self, corner):
        """Corner values of every triangle, shape (triangles, 3, ...), at each texel."""
        return np.einsum('ij,ij...->i...', self.w, corner[self.tri])

    def take(self, image):
        a = np.asarray(image, 'f')
        return a.reshape(self.size * self.size, *a.shape[2:])[self.texel]

    def image(self, values, fill=0.):
        out = np.full((self.size * self.size, *values.shape[1:]), fill, values.dtype)
        out[self.texel] = values
        return out.reshape(self.size, self.size, *values.shape[1:])

    def links(self, reach=2.6):
        """Pairs of texels that touch on the body: neighbours in the map and across UV seams."""
        n = self.size
        pairs = []
        for step in (1, n):
            other = self.texel + step
            ok = other < n * n
            if step == 1:
                ok &= self.col < n - 1
            j = np.where(ok, self.at[np.minimum(other, n * n - 1)], -1)
            near = j >= 0
            i = np.flatnonzero(near)
            j = j[near]
            gap = np.linalg.norm(self.P[i] - self.P[j], axis=1) * 1000.
            close = gap < 3. * np.maximum(self.mm[i], .2) + .5
            pairs.append(np.stack((i[close], j[close]), 1))
        full = np.zeros(len(self.texel), 'i')
        for step in (1, -1, n, -n):
            k = np.clip(self.texel + step, 0, n * n - 1)
            full += self.at[k] >= 0
        rim = np.flatnonzero(full < 4)
        tree = cKDTree(self.P[rim])
        d, k = tree.query(self.P[rim], k=7, distance_upper_bound=reach * .001, workers=4)
        i = np.repeat(rim, 7)
        good = np.isfinite(d).ravel()
        i, j = i[good], rim[k.ravel()[good]]
        facing = np.einsum('ij,ij->i', self.N[i], self.N[j]) > .35
        far = abs(self.row[i] - self.row[j]) + abs(self.col[i] - self.col[j]) > 6
        pairs.append(np.stack((i, j), 1)[facing & far])
        return np.concatenate(pairs)


def project(mesh, view, scale, pad=.03, slots=(0, 1), window=None):
    """First visible surface in an orthographic view, as triangle ids and weights.

    `window` limits it to (x0, z0, x1, z1) in the printed coordinates.
    """
    right, away = (np.array(a, 'd') for a in VIEWS[view])
    x, z = mesh.v @ right, mesh.v[:, 2]
    low, high = np.array([x.min() - pad, z.min() - pad]), np.array([x.max() + pad, z.max() + pad])
    if window:
        sign = 1 if view in ('front', 'left') else -1
        a, b = sorted((window[0] * sign, window[2] * sign))
        low, high = np.array([a, min(window[1::2])]), np.array([b, max(window[1::2])])
    w, h = (np.ceil((high - low) * scale)).astype('i')
    pts = np.stack(((x - low[0]) * scale, (high[1] - z) * scale), 1)[mesh.tri]
    depth = (mesh.v @ -away)[mesh.tri]
    side = max(w, h)
    near = np.full(side * side, 9e9, 'f')
    owner = np.full(side * side, -1, 'i')
    bary = np.zeros((side * side, 3), 'f')
    inside = (pts.max(1) > 0).all(1) & (pts.min(1) < (w, h)).all(1)
    keep = np.flatnonzero(np.isin(mesh.slot, slots) & inside)
    for j, row, col, b in raster(pts[keep], side):
        t = keep[j]
        d = (depth[t] * b).sum(1).astype('f')
        k = row * side + col
        order = np.argsort(-d, kind='stable')
        t, d, k, b = t[order], d[order], k[order], b[order]
        ok = d < near[k]
        near[k[ok]], owner[k[ok]], bary[k[ok]] = d[ok], t[ok], b[ok]
    cut = lambda a: a.reshape(side, side, *a.shape[1:])[:h, :w]
    return cut(owner), cut(bary), low, high


def picture(mesh, images, view, scale=760, grid=.1, ground=(118, 124, 126), window=None):
    """Flat colour of the body and face maps, with a grid in metres."""
    owner, bary, low, high = project(mesh, view, scale, window=window)
    hit = owner >= 0
    t, b = owner[hit], bary[hit]
    uv = np.einsum('ij,ijk->ik', b, mesh.uv[t])
    out = np.full((*owner.shape, 3), ground, 'uint8')
    colour = np.zeros((len(t), 3), 'uint8')
    for slot, im in enumerate(images):
        if im is None:
            continue
        on = mesh.slot[t] == slot
        n = im.shape[0]
        c = np.clip((uv[on, 0] * n).astype('i'), 0, n - 1)
        r = np.clip(((1 - uv[on, 1]) * n).astype('i'), 0, n - 1)
        colour[on] = im[r, c]
    out[hit] = colour
    im = Image.fromarray(out)
    if grid:
        draw, font = ImageDraw.Draw(im, 'RGBA'), ImageFont.load_default(13)
        sign = 1 if view in ('front', 'left') else -1
        for k in range(int(np.ceil(low[0] / grid)), int(high[0] / grid) + 1):
            x = (k * grid - low[0]) * scale
            draw.line([(x, 0), (x, im.height)], fill=(255, 255, 255, 60))
            draw.text((x + 2, 1), f'{sign * k * grid:.3g}', font=font, fill=(255, 255, 90))
        for k in range(int(np.ceil(low[1] / grid)), int(high[1] / grid) + 1):
            y = (high[1] - k * grid) * scale
            draw.line([(0, y), (im.width, y)], fill=(255, 255, 255, 60))
            draw.text((2, y - 14), f'{k * grid:.3g}', font=font, fill=(255, 255, 90))
    return im


def strip(mesh, images, dest, views=('front', 'back', 'left', 'right'), **kw):
    ims = [picture(mesh, images, v, **kw) for v in views]
    out = Image.new('RGB', (sum(i.width for i in ims), max(i.height for i in ims)))
    x = 0
    for im in ims:
        out.paste(im, (x, 0))
        x += im.width
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    out.save(dest, quality=93)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--map', default='D')
    ap.add_argument('--folder', default='flat')
    ap.add_argument('--first', action='store_true', help='Show the pinned maps')
    ap.add_argument('--scale', type=int, default=760, help='Pixels per metre')
    ap.add_argument('--zoom', nargs='+', default=[], metavar='VIEW:X0:Z0:X1:Z1', help='Close crops with a 5 cm grid')
    args = ap.parse_args()
    for i in args.ids:
        mesh = Mesh(i)
        images = []
        for face in (False, True):
            path = core.map_path(mesh.p, args.map, face)
            if args.first:
                part = '_Face' if face else ''
                path = core.PINNED_STAGE / 'Textures' / mesh.p.key / f'T_SJ_{mesh.p.key}{part}_{args.map}.png'
            images.append(np.asarray(Image.open(path).convert('RGB')) if path.is_file() else None)
        dest = core.WORK / 'surface' / args.folder / f'{i:02d}_{args.map}.jpg'
        if args.zoom:
            for k, text in enumerate(args.zoom):
                view, *box = text.split(':')
                file = dest.with_name(f'{i:02d}_{args.map}_{k}.jpg')
                file.parent.mkdir(parents=True, exist_ok=True)
                picture(mesh, images, view, args.scale, .05, window=[float(b) for b in box]).save(file, quality=93)
                print(file)
            continue
        strip(mesh, images, dest, scale=args.scale)
        print(dest)


if __name__ == '__main__':
    main()
