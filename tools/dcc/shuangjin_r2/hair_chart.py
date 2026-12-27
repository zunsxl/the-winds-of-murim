"""Flat views of a head with a millimetre grid, for placing hair guides. Python 3.12.

    python -B hair_chart.py --ids 24 [--sides front left right back top] [--zoom 5]

Coordinates are millimetres from the tip of the nose: X to the person's left,
Y back, Z up. The same numbers go in cast/<NN>/hair.json. --groom draws the
solved cards over the head.
"""
import argparse

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import core
import hair_mesh

Image.MAX_IMAGE_PIXELS = None
# Image right, image up and towards the viewer.
SIDES = {'front': ((1, 0, 0), (0, 0, 1), (0, -1, 0)), 'back': ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
         'left': ((0, 1, 0), (0, 0, 1), (1, 0, 0)), 'right': ((0, -1, 0), (0, 0, 1), (-1, 0, 0)),
         'top': ((1, 0, 0), (0, 1, 0), (0, 0, 1)), 'under': ((1, 0, 0), (0, -1, 0), (0, 0, -1))}


def textures(p, tag='D', pinned=True):
    out = []
    for face in (False, True):
        path = core.map_path(p, tag, face)
        if pinned or not path.is_file():
            part = '_Face' if face else ''
            path = core.PINNED_STAGE / 'Textures' / p.key / f'T_SJ_{p.key}{part}_{tag}.png'
        with Image.open(path) as im:
            out.append(np.asarray(im)[..., :3])
    return out


def lookup(maps, slot, uv):
    """Nearest texel for points that lie on triangles of the given slots."""
    out = np.zeros((len(uv), 3), 'f')
    for k, image in enumerate(maps):
        use = slot == k
        size = len(image)
        c = np.clip((uv[use, 0]*size).astype('i'), 0, size-1)
        r = np.clip(((1.-uv[use, 1])*size).astype('i'), 0, size-1)
        out[use] = image[r, c]
    return out


def scatter(v, tri, step):
    """Evenly spaced points on triangles: triangle index and barycentric weights."""
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    edge = np.maximum.reduce([np.linalg.norm(x, axis=1) for x in (b-a, c-b, a-c)])
    count = np.clip(np.ceil(edge/step), 1, 90).astype('i')
    ids, weights = [], []
    for n in np.unique(count):
        r, s = np.mgrid[:n, :n]
        r, s = (r.ravel()+1/3)/n, (s.ravel()+1/3)/n
        flip = r + s > 1.
        r[flip], s[flip] = 1.-r[flip], 1.-s[flip]
        which = np.flatnonzero(count == n)
        ids.append(np.repeat(which, len(r)))
        weights.append(np.tile(np.stack([1.-r-s, r, s], 1), (len(which), 1)))
    return np.concatenate(ids), np.concatenate(weights)


class Chart:
    def __init__(self, side, box=None, zoom=4.):
        self.axes = np.array(SIDES[side], 'd')
        self.side, self.zoom = side, zoom
        self.box = box or {'front': (-130, -170, 130, 230), 'back': (-130, -170, 130, 230),
                           'left': (-40, -170, 240, 230), 'right': (-240, -170, 40, 230),
                           'top': (-130, -40, 130, 240), 'under': (-130, -240, 130, 40)}[side]
        x0, y0, x1, y1 = self.box
        self.size = round((x1-x0)*zoom), round((y1-y0)*zoom)
        self.depth = np.full(self.size[::-1], -np.inf)
        self.image = np.full((*self.size[::-1], 3), 118., 'f')

    def place(self, points):
        q = points @ self.axes.T
        x0, _, _, y1 = self.box
        return (q[:, 0]-x0)*self.zoom, (y1-q[:, 1])*self.zoom, q[:, 2]

    def dots(self, points, colours, bias=0.):
        x, y, z = self.place(points)
        c, r = np.floor(x).astype('i'), np.floor(y).astype('i')
        ok = (c >= 0) & (r >= 0) & (c < self.size[0]) & (r < self.size[1])
        c, r, z, colours = c[ok], r[ok], z[ok] + bias, colours[ok]
        order = np.argsort(z, kind='stable')
        c, r, z, colours = c[order], r[order], z[order], colours[order]
        win = z > self.depth[r, c]
        self.image[r[win], c[win]] = colours[win]
        self.depth[r[win], c[win]] = z[win]

    def save(self, path, title='', lines=()):
        im = Image.fromarray(self.image.clip(0, 255).astype('uint8'))
        draw = ImageDraw.Draw(im, 'RGBA')
        font = ImageFont.load_default(13)
        x0, y0, x1, y1 = self.box
        names = {'front': '+X', 'back': '-X', 'left': '+Y', 'right': '-Y', 'top': '+X', 'under': '+X'}
        flip = -1 if self.side in ('back', 'right') else 1
        for x in range(int(np.ceil(x0/10.))*10, int(x1)+1, 10):
            strong = x % 50 == 0
            draw.line([((x-x0)*self.zoom, 0), ((x-x0)*self.zoom, im.height)], (0, 255, 255, 120 if strong else 45))
            if x % 20 == 0:
                draw.text(((x-x0)*self.zoom+2, im.height-16), str(x*flip), (255, 255, 0), font)
        for y in range(int(np.ceil(y0/10.))*10, int(y1)+1, 10):
            strong = y % 50 == 0
            draw.line([(0, (y1-y)*self.zoom), (im.width, (y1-y)*self.zoom)], (0, 255, 255, 120 if strong else 45))
            if y % 20 == 0:
                draw.text((2, (y1-y)*self.zoom-14), str(-y if self.side == 'under' else y), (255, 255, 0), font)
        for points, colour in lines:
            x, y, _ = self.place(np.asarray(points, 'd'))
            draw.line(list(zip(x, y)), colour, 2)
        draw.text((6, 4), f'{title} {self.side}  right={names[self.side]}', (255, 255, 255), font)
        path.parent.mkdir(parents=True, exist_ok=True)
        im.save(path)


def draw(i, sides, zoom=4., pinned=True, folder=None, colour=None, box=None, lines=()):
    """colour(points, rgb, triangle, weights) may replace the texture colour."""
    p, mesh = core.person(i), hair_mesh.load(i)
    maps = textures(p, 'D', pinned)
    pieces = [(mesh['v'], mesh['tri'], True), (mesh['gear_v'], mesh['gear_tri'], False)]
    out = []
    for side in sides:
        chart = Chart(side, box, zoom)
        for v, tri, skin in pieces:
            corner = v[tri]
            normal = np.cross(corner[:, 1]-corner[:, 0], corner[:, 2]-corner[:, 0])
            normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
            facing = normal @ chart.axes[2]
            x, y, _ = chart.place(corner.reshape(-1, 3))
            x, y = x.reshape(-1, 3), y.reshape(-1, 3)
            use = np.flatnonzero((facing > .02) & (corner[:, :, 2].max(1) > -130.) & (x.max(1) > 0) &
                                 (y.max(1) > 0) & (x.min(1) < chart.size[0]) & (y.min(1) < chart.size[1]))
            if not len(use):
                continue
            ids, w = scatter(v, tri[use], .85/zoom)
            ids = use[ids]
            w = w.astype('f')
            points = np.einsum('ijk,ij->ik', corner[ids], w)
            if skin:
                rgb = lookup(maps, mesh['slot'][ids], np.einsum('ijk,ij->ik', mesh['uv'][ids], w))
                if colour:
                    rgb = colour(points, rgb, ids, w)
            else:
                rgb = np.tile(np.array([[170., 150., 90.]], 'f'), (len(points), 1))
            chart.dots(points, rgb*(.55 + .45*facing[ids, None]))
        path = (folder or core.WORK / 'hair' / 'charts') / f'{i:02d}_{side}.png'
        chart.save(path, f'{i:02d} {p.key}', lines)
        out.append(path)
    return out


def regions(i):
    """Shows what hair.json selects, so an outline can be corrected by eye."""
    import hair_groom
    groom = hair_groom.Groom(i)
    tint = np.full((len(groom.body.v), 4), 0.)
    wheel = [(80, 200, 255), (255, 170, 60), (190, 110, 255), (120, 255, 130), (255, 110, 170), (255, 240, 90), (90, 130, 255)]
    for k, (name, own) in enumerate(groom.own.items()):
        tint[own] = (*wheel[k % len(wheel)], .45)
    for spec in groom.spec.get('masses', []):
        root, goal = groom.ends(spec)
        tint[root], tint[goal] = (0, 255, 0, .9), (255, 0, 0, .9)

    def colour(points, rgb, tri, w):
        c = np.einsum('ijk,ij->ik', tint[groom.body.tri[tri]], w)
        return rgb*(1.-c[:, 3:])+c[:, :3]*c[:, 3:]
    return colour


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--sides', nargs='+', choices=SIDES, default=['front', 'left', 'right', 'back'])
    ap.add_argument('--zoom', type=float, default=4.)
    ap.add_argument('--box', type=float, nargs=4, help='Image bounds: left, bottom, right, top in mm')
    ap.add_argument('--working', action='store_true', help='Use the working maps')
    ap.add_argument('--regions', action='store_true', help='Tint each mass and lump, with green roots and red ends')
    args = ap.parse_args()
    for i in args.ids:
        paint = regions(i) if args.regions else None
        for path in draw(i, args.sides, args.zoom, not args.working, colour=paint, box=args.box):
            print(path)


if __name__ == '__main__':
    main()
