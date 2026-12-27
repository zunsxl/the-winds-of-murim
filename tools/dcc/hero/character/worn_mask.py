"""Draw the one added texture: which parts of the body map are worn, so that they keep the shine of the approved maps.

  python tools/dcc/hero/character/worn_mask.py            after read_source.py, regions.py and shading_data.py

The delivered mask calls most straps, chains and flowers skin, and some hair ornaments lie in the hair section. The mask marks
both, per texel of the body map. Red: worn, in the body section. Green: ornament, in the hair section. No two faces of the body
share a texel (39 stray ones in 7.4 million), so neither can reach skin or hair elsewhere. No approved file is changed.

Metal, gold, pink cloth and strong local changes of colour give the jewellery and the cloth. Sandal straps have the colour of the
skin, so they are cut along the creases of the mesh, helped by outlines drawn by eye (worn_outline.json). So are the ornaments.
Skin stays skin wherever its colour is clear, also right beside a strap.
"""
import json

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components, maximum_flow
from scipy.spatial import cKDTree

from regions import MAPS, ROOT, load, neighbours, weld

OUTLINE = ROOT / 'ArtSource/Characters/HuaYanHero/worn_outline.json'
OUT = ROOT / 'Staging/Characters/HuaYan/Textures/T_HuaYan_Worn_MSK.png'
N = 4096


class Body:
    """The body, its two sections, and for every used texel its face and its place in space."""

    def __init__(self):
        data, shading = load('BodyClean'), load('shading')
        self.v, self.tri, main = data['v'].astype(float), data['t'], data['m'] == 0
        self.main, self.hair = main, shading['hair'] & main
        self.section = main & ~shading['hair'] & ~shading['eye']
        self.centre = self.v[self.tri].mean(1)
        self.a, self.b, self.edge = neighbours(weld(data['v'])[self.tri])
        self.texels(data['uv'][data['l']].astype(float))
        self.colours()

    def texels(self, uv):
        owner, depth = np.full(N * N, -1, np.int32), np.full(N * N, -9., 'f4')
        place = np.zeros((N * N, 3), 'f4')
        flat = np.stack([uv[..., 0] * N - .5, (1. - uv[..., 1]) * N - .5], -1)
        for rim in (0., 1.5):  # texel centres inside a face first, then the half covered rim around each island
            low = np.ceil(flat.min(1) - rim - 1e-6).astype(int)
            size = np.maximum(np.floor(flat.max(1) + rim + 1e-6).astype(int) - low + 1, 0)
            count = np.where(self.main, size.prod(1), 0)
            order = np.argsort(count)
            total = np.cumsum(count[order])
            for part in np.split(order, np.searchsorted(total, np.arange(0, total[-1] + 1, 6_000_000)[1:])):
                if not count[part].sum():
                    continue
                i = np.repeat(part, count[part])
                k = np.arange(len(i)) - np.repeat(np.cumsum(count[part]) - count[part], count[part])
                x, y = low[i, 0] + k % size[i, 0], low[i, 1] + k // size[i, 0]
                p, q = flat[i], np.stack([x, y], 1).astype(float)
                one, two, off = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], q - p[:, 0]
                area = one[:, 0] * two[:, 1] - one[:, 1] * two[:, 0]
                area = np.where(np.abs(area) < 1e-9, 1e-9, area)
                w1 = (off[:, 0] * two[:, 1] - off[:, 1] * two[:, 0]) / area
                w2 = (one[:, 0] * off[:, 1] - one[:, 1] * off[:, 0]) / area
                bary = np.stack([1. - w1 - w2, w1, w2], 1)
                sides = np.stack([np.linalg.norm(p[:, 2] - p[:, 1], axis=1), np.linalg.norm(two, axis=1),
                                  np.linalg.norm(one, axis=1)], 1)
                near = (bary * np.abs(area)[:, None] / np.maximum(sides, 1e-9)).min(1)
                good = np.nonzero(near >= -rim)[0]
                good = good[np.argsort(near[good])]
                texel = (y[good] % N) * N + x[good] % N
                win = (near[good] > depth[texel]) & ((owner[texel] < 0) | (depth[texel] < 0))
                good, texel = good[win], texel[win]
                owner[texel], depth[texel] = i[good], near[good]
                place[texel] = np.einsum('sc,scx->sx', bary[good], self.v[self.tri[i[good]]])
        self.used = np.nonzero(owner >= 0)[0]
        self.own, self.pos = owner[self.used], place[self.used]

    def mean(self, value):
        faces = len(self.tri)
        return np.bincount(self.own, value, minlength=faces) / np.maximum(np.bincount(self.own, minlength=faces), 1)

    def colours(self):
        def read(tag):
            return np.asarray(Image.open(MAPS / f'T_HuaYan_Body_{tag}.png')).reshape(N * N, -1)[self.used].astype('f4')
        colour, mask, orm = read('D')[:, :3], read('MSK'), read('ORM')
        green = np.maximum(colour[:, 1], 1.)
        self.red, self.blue = np.log(np.maximum(colour[:, 0], 1.) / green), np.log(np.maximum(colour[:, 2], 1.) / green)
        self.light, self.metal, self.skin = colour.mean(1), np.maximum(mask[:, 2], orm[:, 2]), mask[:, 0]
        self.face = np.stack([self.mean(x) for x in (self.red, self.blue, self.light)], 1)
        self.face_metal, face_skin = self.mean(self.metal), self.mean(self.skin)
        self.rough = np.sqrt(np.maximum(self.mean(self.light ** 2) - self.face[:, 2] ** 2, 0.))
        # Bare skin nearby says what skin looks like here. The change against it is 1 where it is clearly something else.
        red, blue, light = self.face.T
        clean = (self.section & (face_skin > 190) & (self.face_metal < 20) & (np.abs(blue + .16) < .09) &
                 (np.abs(red - .27) < .14) & (self.rough < 7) & (light > 110))
        self.nearby = self.around(clean, 60)
        base = self.nearby[self.own]
        self.change = np.maximum.reduce([np.abs(self.red - base[:, 0]) / .13, np.abs(self.blue - base[:, 1]) / .085,
                                         np.abs(np.log(np.maximum(self.light, 1.) / base[:, 2])) / .33, self.metal / 75.])

    def around(self, faces, count):
        faces = np.nonzero(faces)[0]
        index = cKDTree(self.centre[faces]).query(self.centre, k=count, workers=-1)[1]
        return np.stack([np.median(self.face[faces, i][index], 1) for i in range(3)], 1)

    def visible(self, view):
        """Index of the front face in every cell of a side view."""
        x0, x1, z0, z1 = view['box']
        scale, turn = view['perMetre'], np.radians(view['azimuth'])
        wide, high = round((x1 - x0) * scale), round((z1 - z0) * scale)
        q = np.stack([self.v @ [np.cos(turn), np.sin(turn), 0.], self.v[:, 2], self.v @ [np.sin(turn), -np.cos(turn), 0.]], 1)[self.tri]
        normal = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        side = {'left': self.centre[:, 0] > 0, 'right': self.centre[:, 0] < 0}.get(view.get('foot'), True)
        seen = np.nonzero(self.main & side & (normal[:, 2] > 0) & (q[..., 0].max(1) > x0) & (q[..., 0].min(1) < x1) &
                          (q[..., 1].max(1) > z0) & (q[..., 1].min(1) < z1))[0]
        i = np.repeat(seen, (np.linalg.norm(normal[seen], axis=1) * scale * scale).astype(int) + 2)
        r = np.random.default_rng(0).random((len(i), 2))
        over = r.sum(1) > 1
        r[over] = 1 - r[over]
        p = np.einsum('sc,scx->sx', np.c_[1 - r.sum(1), r], q[i])
        x, y = ((p[:, 0] - x0) * scale).astype(int), ((z1 - p[:, 1]) * scale).astype(int)
        good = np.nonzero((p[:, 0] >= x0) & (p[:, 1] <= z1) & (x < wide) & (y < high))[0]
        good = good[np.argsort(p[good, 2], kind='stable')]
        out = np.full((high, wide), -1)
        out[y[good], x[good]] = i[good]
        return out

    def outlined(self, view, key, share):
        seen = self.visible(view)
        paper = Image.new('1', seen.shape[::-1])
        for line in view.get(key, []):
            ImageDraw.Draw(paper).polygon([((x - view['box'][0]) * view['perMetre'], (view['box'][3] - z) * view['perMetre'])
                                           for x, z in line], fill=1)
        faces, count = np.unique(seen[seen >= 0], return_counts=True)
        inside, part = np.unique(seen[np.asarray(paper) & (seen >= 0)], return_counts=True)
        return inside[part / count[np.searchsorted(faces, inside)] > share]

    def groups(self, faces):
        """Size of the connected patch every face lies in, among faces of the same value."""
        same = faces[self.a] == faces[self.b]
        n = len(self.tri)
        group = connected_components(coo_matrix((np.ones(same.sum()), (self.a[same], self.b[same])), (n, n)), False)[1]
        return group, np.bincount(group)[group]

    def ring(self, faces, times):
        for _ in range(times):
            wider = faces.copy()
            wider[self.a[faces[self.b]]] = True
            wider[self.b[faces[self.a]]] = True
            faces = wider
        return faces

    def cut(self, area, score):
        """Minimum cut inside `area`. Positive score favours worn, and concave edges are cheap to cut."""
        faces = np.nonzero(area)[0]
        n = len(faces)
        place = np.full(len(self.tri), -1)
        place[faces] = np.arange(n)
        both = area[self.a] & area[self.b]
        a, b, edge = self.a[both], self.b[both], self.edge[both]
        p = self.v[self.tri]
        normal = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        size = np.linalg.norm(normal, axis=1)
        normal = normal / np.maximum(size, 1e-14)[:, None]
        side = self.centre[b] - self.centre[a]
        side /= np.maximum(np.linalg.norm(side, axis=1), 1e-12)[:, None]
        fold = ((normal[a] - normal[b]) * -side).sum(1)
        points = np.zeros((self.welded().max() + 1, 3))
        points[self.welded()] = self.v
        link = np.where(fold > .08, .12, 1.) * np.linalg.norm(points[edge[:, 0]] - points[edge[:, 1]], axis=1) * 1e5
        pull = score[faces] * size[faces] * 5e7
        a, b = place[a], place[b]
        rows = np.r_[np.full(n, n), np.arange(n), a, b]
        cols = np.r_[np.arange(n), np.full(n, n + 1), b, a]
        caps = np.r_[np.maximum(pull, 0), np.maximum(-pull, 0), link, link].astype('i4')
        graph = coo_matrix((caps, (rows, cols)), (n + 2, n + 2)).tocsr()
        left = graph - maximum_flow(graph, n, n + 1).flow
        left.data = np.maximum(left.data, 0)
        left.eliminate_zeros()
        reach = breadth_first_order(left, n, return_predecessors=False)
        out = np.zeros(len(self.tri), bool)
        out[faces[reach[reach < n]]] = True
        return out

    def welded(self):
        if not hasattr(self, '_welded'):
            self._welded = weld(self.v.astype('f4'))
        return self._welded


def cells(points, size):
    return (np.unique(np.floor(points / size).astype('i8'), axis=0) + .5) * size


def within(points, others, reach):
    return np.isfinite(cKDTree(others).query(points, distance_upper_bound=reach, workers=-1)[0])


def without_specks(body, texels, least):
    """Drop groups of 1.5 mm cells smaller than `least`."""
    index = np.nonzero(texels)[0]
    cell, inverse = np.unique(np.floor(body.pos[index] / .0015).astype('i8'), axis=0, return_inverse=True)
    pairs = cKDTree((cell + .5) * .0015).query_pairs(.0032, output_type='ndarray')
    group = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), (len(cell),) * 2), False)[1]
    out = np.zeros(len(texels), bool)
    out[index[(np.bincount(group)[group] >= least)[inverse.ravel()]]] = True
    return out


def closed(body, texels, area, grow, shrink):
    """Fill gaps in space: grow, then shrink by nearly as much, inside `area`."""
    index = np.nonzero(area)[0]
    grown = within(body.pos[index], cells(body.pos[texels], .0005), grow)
    out = texels & area
    inside = index[grown]
    out[inside[~within(body.pos[inside], cells(body.pos[index[~grown]], .0005), shrink)]] = True
    return out


def ornaments(body, views):
    """Faces of the hair section that belong to a moulded ornament."""
    pick = np.zeros(len(body.tri), bool)
    for view in views:
        pick[body.outlined(view, 'worn', .5)] = True
    pick &= body.hair
    group, size = body.groups(np.where(body.hair, pick, 2))
    touched = np.zeros(len(size), bool)
    for one, two in ((body.a, body.b), (body.b, body.a)):
        touched[group[two[pick[one] & body.hair[two] & ~pick[two]]]] = True
    pick |= body.hair & ~pick & (size < 40) & touched[group]
    size = body.groups(np.where(body.hair, pick, 2))[1]
    pick &= size >= 4
    # Trim the rim along creases, and where it has the colour of the hair around it.
    zone = body.hair & (body.centre[:, 2] > 1.5) & body.ring(pick, 3)
    hair = body.around(body.hair & ~body.ring(pick, 3) & (body.centre[:, 2] > 1.5), 40)
    red, blue, light = body.face.T
    other = np.maximum.reduce([np.abs(red - hair[:, 0]) / .12, np.abs(blue - hair[:, 1]) / .07,
                               np.log(np.maximum(light, 1.) / hair[:, 2]) / .35, (body.rough - 13) / 8,
                               (body.face_metal - 20) / 40])
    score = np.clip(other - 1., -1, 1) * .6
    score[pick & ~body.ring(~(pick | ~body.hair), 2)] = 1.5
    score[zone & ~body.ring(pick, 1)] = -1.5
    keep = body.cut(zone, score) | (pick & ~zone) | (pick & (other > 1.4))
    size = body.groups(np.where(body.hair, keep, 2))[1]
    return np.where(body.hair & (size < 5) & body.ring(pick, 2), ~keep, keep) & body.hair


def sandals(body, views):
    """Faces of the feet that belong to straps and soles."""
    high = body.centre[:, 2]
    area = body.section & (high < .15)
    score = np.clip((body.mean(np.clip(body.change, 0, 1.5)) - .42) / .35, -.6, 1.) * .6
    score[high < .021] = 1.
    drawn = np.zeros(len(high))
    for view in views:  # later views win
        for key, value in (('skin', -3.), ('worn', 3.)):
            faces = body.outlined(view, key, .6)
            drawn[faces if value > 0 else faces[high[faces] > .0235]] = value
    worn = body.cut(area, np.where(drawn != 0, drawn, score))
    for _ in range(2):
        size = body.groups(np.where(area, worn, 2))[1]
        worn = np.where(area & (size < 10), ~worn, worn)
    return worn


def jewellery(body):
    """Texels of cloth, chains and flowers between ankle and neck."""
    x, y, z = body.pos.T
    wide, front, change = np.abs(x), y < 0, body.change
    gold = (body.blue < -.36) | (body.metal > 75)
    pink = (body.blue > -.045) & (body.red > .12) & (z < 1.30)
    real = gold | pink | (body.light < body.nearby[body.own, 2] * .90) | (body.rough[body.own] > 13)  # not light painted on skin
    hand = (wide > .28) & ((z < .885) | (z > .945) & (z < 1.05))
    shade = (z < .80) & ~((body.blue > -.075) | (body.metal > 75))  # skin under the bottom is brown, the cloth is pink
    arm = (x < -.175) & (z > 1.07) & (z < 1.30)
    cleavage = front & (z > 1.152) & (wide < np.interp(z, [1.152, 1.17, 1.20, 1.24], [.012, .016, .02, .03]))
    armpit = (wide > .105) & (z > 1.185) & (z < 1.32) & ~arm & (y > -.07)
    nape = (z > 1.28) & (y > .02) & (wide > .055)
    area = body.section[body.own] & (z > .13) & (z < 1.41) & ~hand & ~shade & ~cleavage & ~armpit & ~nape
    seed = without_specks(body, area & (gold | pink | (body.skin < 100) & (change > .8) & (z < 1.30)), 14)
    chains = ((z > .925) & (z < 1.025) & (wide < .21) & ~(front & (z > .985) & (wide < .03)) |
              (z > 1.07) & (z < 1.165) & (wide < .21) | arm | (wide > .28) & (z > .885) & (z < .945))
    seed |= without_specks(body, area & chains & (change > .8) & real, 8)
    trim = area & (change > .85) & real & within(body.pos, cells(body.pos[seed], .0007), .0035)
    return closed(body, seed | trim, area, .0035, .0033)


def headdress(body, ornament):
    """Texels of the ornaments that lie in the body section of the head."""
    x, y, z = body.pos.T
    face = (z < 1.512) & (y < -.045) & (np.abs(x) < .078)
    area = body.section[body.own] & (z > 1.41) & ~face
    gold = without_specks(body, area & (z > 1.558) & ((body.blue < -.36) | (body.metal > 75)), 12)
    pick = ornament[body.own]
    off = np.abs(x - .001)  # the chain painted on the forehead hangs in a V with a drop in the middle
    band = (np.abs(z - np.interp(off, [0., .017, .034], [1.5355, 1.540, 1.549])) < .0055) & (off < .032)
    drop = (off < .0055) & (z > 1.514) & (z < 1.537)
    chain = area & (y < 0) & (band | drop) & (body.change > .7)
    leaf = area & (x < -.06) & (y < 0) & (y > -.065) & (z > 1.496) & (z < 1.536) & (body.rough[body.own] > 11)  # by the right ear
    gold |= without_specks(body, chain | leaf, 8)
    near = within(body.pos, cells(body.pos[gold], .001), .010) | within(body.pos, cells(body.pos[pick], .001), .005)
    seed = gold | pick | area & (z > 1.558) & near & ((body.rough[body.own] > 11) | (body.light > 150))
    return closed(body, seed, area | pick, .005, .0045) & area


def draw():
    body, outline = Body(), json.loads(OUTLINE.read_text(encoding='utf8'))
    ornament = ornaments(body, outline['ornaments'])
    foot = body.section & (body.centre[:, 2] < .15)
    worn = np.where(foot[body.own], sandals(body, outline['sandals'])[body.own], jewellery(body) | headdress(body, ornament))
    worn &= body.section[body.own]
    green = ornament[body.own]
    picture = np.zeros((N * N, 3), 'u1')
    picture[body.used, 0], picture[body.used, 1] = worn * 255, green * 255
    empty = np.ones(N * N, bool)
    empty[body.used] = False
    far, index = distance_transform_edt(empty.reshape(N, N), return_indices=True)  # carry each island 16 texels outward
    picture = picture.reshape(N, N, 3)[index[0], index[1]]
    picture[far > 16] = 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(picture).save(OUT, optimize=True)
    called_skin = body.section[body.own] & (body.skin > 100) & (body.metal < 75)
    return dict(bodyTexels=int(body.section[body.own].sum()), wornTexels=int(worn.sum()),
                wornTexelsTheApprovedMaskCallsSkin=int((worn & called_skin).sum()),
                hairFaces=int(body.hair.sum()), ornamentFaces=int(ornament.sum()), ornamentTexels=int(green.sum()))


if __name__ == '__main__':
    print('HERO worn mask', json.dumps(draw()))
