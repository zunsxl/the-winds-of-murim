"""Which garment every texel belongs to, and how its cloth runs. Python 3.12.

    python -B surface_parts.py --ids 24 [--size 1024]     draws the garments flat

cast/<NN>/surface.json lists the garments. A seed is a view and a line of
points in metres read off the flat pictures, such as "front -0.3 1.35 -0.4 1.3".
Labels spread from the seeds over the body, along the surface and across UV
seams, and stop where the paint or the form changes. --zoom VIEW:X0:Z0:X1:Z1
draws close crops. Judge labels at --size 1536, the size the bake uses.

Keys of a garment. Only material, dye and seeds are needed.
  material  hemp linen quilt silk leather lacquer timber iron bronze
  dye       sRGB hex. The tile darkens it, so choose it a little light.
  layer     Higher lies on top and throws the contact shade on what is under it.
  seeds     Also "at X Y Z ..." in metres, for places no flat view can see.
            Seeds on the brow reach the face map too (surface_rim.py).
  areas     Same form, but a closed outline whose inside is this garment for good.
  mirror    true repeats every seed and area on the other side.
  grain     Degrees the thread is turned. 90 for sashes, wraps and headbands.
  thin      true for cords and bows, so smoothing does not eat them.
  turned    true for a turned-back cuff, whose two faces are separate panels.
  round     Millimetres. Straightens this garment's border. 5 to 8 cures a torn edge.
  straight  true ends it in one flat cut round the arm or leg, as a sewn cuff does.
            Turned cuffs have it unless you say false.
  lift rich As beside the garments, for this one alone.
  brow      Hats only: metres above the ground. Below it the forehead stays bare.
  hem_of, width   Makes it a band along another garment's hem, width in mm.
  wear fade marks dirt   0 to 1, about .5: rubbed edges, sun, old paint marks, dust.
  hem       Millimetres from edge to stitching, 0 for none.
  fold      Strength of the folds, 1 is normal.
  rough     Added to the roughness, such as .05.
  calm      0 to 1, how much of the first pass's normal map stays.
  raw       Leather only, 0 to 1: undressed hide with pores, scuffs and hand marks.
  figure    Silk only: width of the woven pattern in mm, three round flowers across. 108 is its true size.
  pattern   lamellar or band. leaf, lace and thread tune them.
  studs     {dye, radius mm, least mm, between [low, high] metres}
  patches   "view x z width height degrees tint", sizes in metres.
Keys beside garments.
  skin      age veins work soil 0 to 1, tone [L, a, b] added to the face's own tone.
            tones and stains for single parts of a limb, see surface_skin.py.
  rubs      "view x z radius strength", a place that hands or straps polish.
  lift      How much dark cloth is lightened, for this person. surface_palette.LIFT is the default.
  rich      0 to 1, how much of the gain in chroma clear hues keep. surface_palette.RICH is the default.
  equipment Slot, dye, quiet and wear for first-pass props, by piece name.
  reserved  head, hair and skin: seeds, areas and mirror. head and hair stay as Face
            and Hair paint them. {"auto": false} ignores the first pass's mask of
            that part, which then needs seeds or areas of its own.
Automatic labels come first, then garment seeds, reserved seeds, garment areas
and reserved areas. Later ones win, and reserved areas hold after rounding.
"""
import argparse

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from scipy import sparse
from scipy.sparse import csgraph
from scipy.sparse.linalg import splu

import core
from surface_atlas import VIEWS, Atlas, Mesh, picture, project, strip

HEAD, HAIR, SKIN = 'head', 'hair', 'skin'
PROTECTED = (HEAD, HAIR)          # Face and Hair own these texels.
DIGITS = ('thumb', 'index', 'middle', 'ring', 'pinky')
RAY = 1000                        # pixels per metre when a seed looks for the surface


def linear(c):
    c = np.asarray(c, 'f')
    return np.where(c > .04045, ((c + .055) / 1.055)**2.4, c / 12.92).astype('f')


def srgb(c):
    c = np.clip(c, 0., 1.)
    return np.where(c > .0031308, 1.055 * np.maximum(c, 1e-7)**(1 / 2.4) - .055, 12.92 * c).astype('f')


def hexed(text):
    return linear(np.array([int(text[k:k + 2], 16) for k in (0, 2, 4)]) / 255.)


def lab(rgb):
    """CIELAB from linear colour. Good enough to measure how different two paints look."""
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]], 'f')
    t = (rgb @ m.T) / np.array([.9505, 1., 1.089], 'f')
    f = np.where(t > .008856, np.cbrt(np.maximum(t, 1e-8)), 7.787 * t + 16 / 116)
    return np.stack((116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])), -1).astype('f')


def settings(i):
    data = core.settings(i, 'surface')
    if 'garments' not in data:
        raise FileNotFoundError(f'cast/{i:02d}/surface.json needs garments')
    return data


def strokes(text, mirror):
    view, *numbers = text.split()
    pts = np.array(numbers, 'd').reshape(-1, 2)
    yield view, pts
    if mirror:
        yield {'left': 'right', 'right': 'left'}.get(view, view), pts * ((-1, 1) if view in ('front', 'back') else (1, 1))


class Rays:
    """First visible surface point under a spot in a flat view."""

    def __init__(self, mesh):
        self.mesh, self.views, self.slot = mesh, {}, 0        # Slot 1 looks at the face map

    def look(self, view, pts):
        if view not in self.views:
            self.views[view] = project(self.mesh, view, RAY)
        owner, bary, low, high = self.views[view]
        # The printed coordinates are world X for front and back, and Y for the sides.
        sign = 1 if view in ('front', 'left') else -1
        col = ((pts[:, 0] * sign - low[0]) * RAY).round().astype('i')
        row = ((high[1] - pts[:, 1]) * RAY).round().astype('i')
        ok = (col >= 0) & (row >= 0) & (col < owner.shape[1]) & (row < owner.shape[0])
        t, b = owner[row[ok], col[ok]], bary[row[ok], col[ok]]
        ok = (t >= 0) & (self.mesh.slot[t] == self.slot)
        return t[ok], b[ok]

    def covers(self, view, pts):
        """Whether the face map lies under these spots. surface_rim.py takes such seeds."""
        self.slot = 1
        hit = len(self.line(view, pts)[0]) > 0
        self.slot = 0
        return hit

    def line(self, view, pts):
        if len(pts) == 1:
            k = np.mgrid[-2:3, -2:3].reshape(2, -1).T * .001
            return self.look(view, pts + k)
        out = []
        for a, b in zip(pts, pts[1:]):
            n = max(2, int(np.linalg.norm(b - a) * 500))
            out.append(a + (b - a) * np.linspace(0, 1, n)[:, None])
        return self.look(view, np.concatenate(out))

    def area(self, view, pts):
        """Every visible point inside a polygon."""
        low, high = pts.min(0), pts.max(0)
        x, z = np.meshgrid(np.arange(low[0], high[0], .0012), np.arange(low[1], high[1], .0012))
        grid = np.stack((x.ravel(), z.ravel()), 1)
        return self.look(view, grid[inside(grid, pts)])

    def seen(self, view, pts, atlas, slack=.002):
        """Every texel that lies inside a polygon and in plain view. No dense texel is skipped."""
        across, toward = 0 if view in ('front', 'back') else 1, np.array(VIEWS[view][1], 'd')
        k = np.flatnonzero(inside(atlas.P[:, [across, 2]], pts) & (atlas.N @ toward > .12))
        self.look(view, pts[:1])                      # Draws the view on first use
        owner, bary, low, high = self.views[view]
        sign = 1 if view in ('front', 'left') else -1
        col = ((atlas.P[k, across] * sign - low[0]) * RAY).round().astype('i')
        row = ((high[1] - atlas.P[k, 2]) * RAY).round().astype('i')
        t, b = owner[row, col], bary[row, col]
        front = np.einsum('ij,ijk->ik', b, self.mesh.v[self.mesh.tri[t]])
        return k[(t >= 0) & ((front - atlas.P[k]) @ toward < slack)]


def inside(points, polygon):
    out = np.zeros(len(points), bool)
    for a, b in zip(polygon, np.roll(polygon, -1, 0)):
        cross = (a[1] > points[:, 1]) != (b[1] > points[:, 1])
        with np.errstate(divide='ignore', invalid='ignore'):
            out ^= cross & (points[:, 0] < (b[0] - a[0]) * (points[:, 1] - a[1]) / (b[1] - a[1]) + a[0])
    return out


def texels(atlas, t, b):
    uv = np.einsum('ij,ijk->ik', b, atlas.mesh.uv[t])
    n = atlas.size
    col = np.clip((uv[:, 0] * n).astype('i'), 0, n - 1)
    row = np.clip(((1 - uv[:, 1]) * n).astype('i'), 0, n - 1)
    k = atlas.at[row * n + col]
    return k[k >= 0]


def segment(atlas, colour, mask, conf):
    """Names, the label of each texel, the labels that reserved areas fix (-1 elsewhere), and what garment areas hold.

    `colour` is linear paint, `mask` the first pass's skin and hair.
    """
    mesh = atlas.mesh
    names = [*conf['garments']]
    for extra in (HEAD, HAIR, SKIN):
        if extra not in names:
            names.append(extra)
    seed = np.full(len(atlas.texel), -1, 'i')
    limb = mesh.limb[mesh.tri[atlas.tri, 0]]
    digits = np.isin(limb, [n for n in mesh.groups if n.startswith(DIGITS)])
    head = np.isin(limb, ('head', 'neck_01', 'neck_02'))
    reserved = conf.get('reserved', {})
    for name, on in ((SKIN, digits & (mask[:, 0] > .55)), (HEAD, head & (mask[:, 0] > .85)), (HAIR, head & (mask[:, 2] > .9))):
        if reserved.get(name, {}).get('auto', True):
            seed[on] = names.index(name)
    rays = Rays(mesh)
    for name, g in (*conf['garments'].items(), *reserved.items()):
        for text in g.get('seeds', ()):
            if text.startswith('at '):
                far, k = cKDTree(atlas.P).query(np.array(text.split()[1:], 'd').reshape(-1, 3), workers=4)
                if far.max() > .006:
                    print(f'MISSED {mesh.p.i:02d} {name}: "{text}" is {far.max() * 1000:.0f} mm off the surface', flush=True)
                seed[k[far <= .006]] = names.index(name)
                continue
            for view, pts in strokes(text, g.get('mirror', False)):
                k = texels(atlas, *rays.line(view, pts))
                if not len(k) and not rays.covers(view, pts):
                    print(f'MISSED {mesh.p.i:02d} {name}: "{text}" finds no body surface', flush=True)
                seed[k] = names.index(name)
    drawn = np.zeros(len(seed), bool)
    for name, g in (*conf['garments'].items(), *reserved.items()):
        for text in g.get('areas', ()):
            for view, pts in strokes(text, g.get('mirror', False)):
                for k in (texels(atlas, *rays.area(view, pts)), rays.seen(view, pts, atlas)):
                    seed[k], drawn[k] = names.index(name), True
    traced = np.full(len(seed), -1, 'i')
    for name, g in reserved.items():
        for text in g.get('areas', ()):
            for view, pts in strokes(text, g.get('mirror', False)):
                traced[rays.seen(view, pts, atlas)] = names.index(name)
    return names, spread(atlas, lab(colour) * (.55, 1.25, 1.25), seed), traced, drawn


def spread(atlas, paint, seed):
    """Labels run from the seeds along the surface and stop where the paint or the form changes."""
    links = atlas.links()
    i, j = links.T
    gap = np.linalg.norm(atlas.P[i] - atlas.P[j], axis=1) * 1000.
    jump = np.linalg.norm(paint[i] - paint[j], axis=1)
    bend = 1. - np.clip(np.einsum('ij,ij->i', atlas.N[i], atlas.N[j]), -1, 1)
    cost = .03 * gap + np.maximum(jump - .6, 0.) + 9. * bend + .004
    n = len(seed)
    known = np.flatnonzero(seed >= 0)
    # One hidden source feeds every seed, so a single search serves all labels.
    graph = sparse.coo_matrix((np.r_[cost, np.full(len(known), 1e-6)],
                               (np.r_[i, np.full(len(known), n)], np.r_[j, known])), (n + 1, n + 1)).tocsr()
    dist, before = csgraph.dijkstra(graph, directed=False, indices=n, return_predecessors=True)
    root = np.where(before < 0, np.arange(n + 1), before)
    root[known], root[n] = known, n
    for _ in range(32):
        after = root[root]
        if np.array_equal(after, root):
            break
        root = after
    label = np.where(np.isfinite(dist[:n]), seed[np.minimum(root[:n], n - 1)], -1)
    lost = np.flatnonzero(label < 0)
    if len(lost):
        ok = np.flatnonzero(label >= 0)
        label[lost] = label[ok[cKDTree(atlas.P[ok]).query(atlas.P[lost], workers=4)[1]]]
    return label.astype('i')


def corners_welded(mesh, ids, panel, theta):
    """Split the surface into panels. Returns one point index per triangle corner."""
    tri = mesh.tri[ids]
    n = len(ids)
    edge = np.concatenate([tri[:, [a, b]] for a, b in ((0, 1), (1, 2), (2, 0))])
    owner = np.tile(np.arange(n), 3)
    corner = np.concatenate([np.stack((np.arange(n) * 3 + a, np.arange(n) * 3 + b), 1)
                             for a, b in ((0, 1), (1, 2), (2, 0))])
    turn = edge[:, 0] > edge[:, 1]
    edge[turn], corner[turn] = edge[turn][:, ::-1], corner[turn][:, ::-1]
    order = np.lexsort((edge[:, 1], edge[:, 0]))
    edge, owner, corner = edge[order], owner[order], corner[order]
    same = np.flatnonzero((edge[1:] == edge[:-1]).all(1))
    a, b = owner[same], owner[same + 1]
    joined = (panel[a] == panel[b]) & (abs(theta[a] - theta[b]) < np.pi)
    s = same[joined]
    i = np.r_[corner[s, 0], corner[s, 1]]
    j = np.r_[corner[s + 1, 0], corner[s + 1, 1]]
    graph = sparse.coo_matrix((np.ones(len(i)), (i, j)), (3 * n, 3 * n))
    count, point = csgraph.connected_components(graph, directed=False)
    return count, point.reshape(n, 3)


def limb_axis(mesh, ids, label, normal, area):
    """Direction of the warp, the place beside the limb and a part name, per triangle.

    A trouser leg is a tube of its own. A skirt over the same leg belongs to the
    trunk: it has no side that faces the other leg.
    """
    limb = mesh.limb[mesh.tri[ids]]
    centre = mesh.v[mesh.tri[ids]].mean(1)
    along = np.tile(np.array([0., 0., 1.]), (len(ids), 1))
    middle = np.median(centre[(centre[:, 2] > mesh.p.height * .5) & (abs(centre[:, 0]) < .1)], 0)
    origin = np.tile([0., middle[1], 0.], (len(ids), 1))
    part = np.zeros(len(ids), 'i')
    for k, side in enumerate(('_l', '_r')):
        for start, stop, parts, code in (('upperarm', 'lowerarm', ('upperarm',), 1),
                                         ('lowerarm', 'hand', ('lowerarm', 'hand', *DIGITS), 1),
                                         ('thigh', 'calf', ('thigh',), 2), ('calf', 'foot', ('calf', 'foot', 'ball'), 2)):
            on = np.zeros(len(ids), 'i')
            for name in parts:
                on += (np.char.startswith(limb, name) & np.char.endswith(limb, side)).sum(1)
            on = on >= 2
            if code == 2:
                inner = normal[:, 0] * (1 if k == 0 else -1) < -.5
                count = label.max() + 1
                share = np.bincount(label[on], (area * inner)[on], count) / np.maximum(np.bincount(label[on], area[on], count), 1e-12)
                on &= share[label] > .10
            a, b = mesh.joint[start + side][0], mesh.joint[stop + side][0]
            along[on] = (a - b) / np.linalg.norm(a - b)
            origin[on] = a
            part[on] = code * 2 + k
    return along, centre - origin, part, centre


def grain(mesh, label, names, conf):
    """Detail coordinates in metres at each corner of the body triangles.

    `label` is one garment index per body triangle. Within a panel the map is
    the least-squares fit to one metre of cloth per metre of surface, with the
    warp along the limb or up the body.
    """
    ids = np.flatnonzero(mesh.body)
    a, b, c = np.moveaxis(mesh.v[mesh.tri[ids]], 1, 0)
    n = np.cross(b - a, c - a)
    double = np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    n /= double[:, None]
    along, arm, part, centre = limb_axis(mesh, ids, label, n, double)
    turn = np.array([conf['garments'].get(k, {}).get('grain', 0.) for k in names])[label]
    # Caps and kerchiefs are domes. They turn about the head and are sewn from a front and two sides.
    dome = ((mesh.limb[mesh.tri[ids]] == 'head').sum(1) >= 2) & (abs(turn - 90.) > 30.)
    if dome.any():
        arm[dome, :2] = centre[dome, :2] - np.median(centre[dome, :2], 0)
    warp = along - n * np.einsum('ij,ij->i', along, n)[:, None]
    size = np.linalg.norm(warp, axis=1)
    # Where a surface faces along the limb, lay the warp outward from the axis.
    out = arm - along * np.einsum('ij,ij->i', arm, along)[:, None]
    facing = np.einsum('ij,ij->i', out, n) / np.maximum(np.linalg.norm(out, axis=1), 1e-9)
    out = out - n * np.einsum('ij,ij->i', out, n)[:, None]
    warp = np.where(size[:, None] > .12, warp, -out)
    warp /= np.maximum(np.linalg.norm(warp, axis=1, keepdims=True), 1e-9)
    weft = np.cross(warp, n)
    # On a dome "up" turns round behind the crown. Each head panel keeps one weft across it instead.
    around = np.arctan2(arm[:, 0], -arm[:, 1])
    middle = np.where(abs(around) < 1.05, 0., np.sign(around) * 2.09)
    level = np.stack((np.cos(middle), np.sin(middle), np.zeros(len(ids))), 1)
    level -= n * np.einsum('ij,ij->i', level, n)[:, None]
    level /= np.maximum(np.linalg.norm(level, axis=1, keepdims=True), 1e-9)
    weft[dome], warp[dome] = level[dome], np.cross(n, level)[dome]
    turn = np.radians(turn)
    warp, weft = (warp * np.cos(turn)[:, None] + weft * np.sin(turn)[:, None],
                  weft * np.cos(turn)[:, None] - warp * np.sin(turn)[:, None])
    # Angle about the limb with the cut at the back, under the sleeve or on the inseam.
    front = np.where((part // 2 == 1)[:, None], (0., 0., 1.), (0., -1., 0.))
    front = np.where((part // 2 == 2)[:, None], (1., 0., 0.), front) * np.where(part == 5, -1., 1.)[:, None]
    side = np.cross(along, front)
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    ahead = np.cross(side, along)
    theta = np.arctan2(np.einsum('ij,ij->i', arm, side), np.einsum('ij,ij->i', arm, ahead))
    part[dome] = 7 + np.sign(middle[dome]).astype('i')
    # A turned-back cuff or a hanging tail has two faces. Each gets its own panel, or the thread is squeezed at the fold.
    turned = [names.index(k) for k, g in conf['garments'].items() if g.get('turned')]
    inner = facing < np.where(np.isin(label, turned), 0., -.35)
    count, point = corners_welded(mesh, ids, (label * 16 + part) * 2 + inner, theta)
    # Gradient of each corner's hat function, then the normal equations.
    corners = mesh.v[mesh.tri[ids]]
    hats = [np.cross(n, corners[:, (k + 2) % 3] - corners[:, (k + 1) % 3]) / double[:, None] for k in range(3)]
    area = double * .5
    rows, cols, vals = [], [], []
    right = np.zeros((count, 2))
    for p in range(3):
        for k, e in enumerate((weft, warp)):
            np.add.at(right[:, k], point[:, p], area * np.einsum('ij,ij->i', hats[p], e))
        for q in range(3):
            rows.append(point[:, p])
            cols.append(point[:, q])
            vals.append(area * np.einsum('ij,ij->i', hats[p], hats[q]))
    matrix = sparse.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                               (count, count)).tocsc()
    solved = splu(matrix + sparse.identity(count, format='csc') * 1e-9).solve(right)
    out = np.zeros((len(mesh.tri), 3, 2), 'f')
    out[ids] = solved[point]
    return out


def by_triangle(atlas, label, count):
    votes = np.bincount(atlas.tri.astype('q') * count + label, minlength=len(atlas.mesh.tri) * count)
    votes = votes.reshape(-1, count)
    out = votes.argmax(1)
    empty = (votes.sum(1) == 0) & atlas.mesh.body
    if empty.any():
        centre = atlas.mesh.v[atlas.mesh.tri].mean(1)
        full = np.flatnonzero(votes.sum(1) > 0)
        out[empty] = out[full[cKDTree(centre[full]).query(centre[empty])[1]]]
    return out


def pinned(p, tag, size=None, face=False):
    part = '_Face' if face else ''
    im = Image.open(core.PINNED_STAGE / 'Textures' / p.key / f'T_SJ_{p.key}{part}_{tag}.png').convert('RGB')
    if size and im.width != size:
        im = im.resize((size, size), Image.LANCZOS if tag in 'DN' else Image.BILINEAR)
    return np.asarray(im, 'f') / 255.


def smoothed_paint(p, size):
    d = pinned(p, 'D')
    s = d.shape[0] / size * .8
    d = np.stack([ndi.gaussian_filter(d[..., c], s) for c in range(3)], -1)
    im = [np.asarray(Image.fromarray(d[..., c]).resize((size, size), Image.BOX)) for c in range(3)]
    return linear(np.stack(im, -1))


def round_off(atlas, label, names, thin=(), sigma=.0027, rounds=2, only=None):
    """Straighten garment borders on the body itself, so a strap has a clean edge across UV seams.

    `only` names one garment whose border alone moves, then also against skin and head.
    """
    links = atlas.links()
    cut = label[links[:, 0]] != label[links[:, 1]]
    if only is not None:
        cut &= (label[links] == names.index(only)).any(1)
    if not cut.any():
        return label
    fixed = np.isin(label, [names.index(k) for k in ((HAIR, HEAD, *thin) if only is None else (HAIR, *thin)) if k != only])
    d, _ = cKDTree(atlas.P[np.unique(links[cut])]).query(atlas.P, distance_upper_bound=2.6 * sigma, workers=4)
    k = np.flatnonzero(np.isfinite(d) & ~fixed)
    count, voters = 56, np.arange(len(label))
    if only is not None:
        # Enough voters to fill the whole circle, however wide it is.
        count, inside = 160, np.pi * (2.6 * sigma * 1000. / float(np.median(atlas.mm)))**2
        voters = np.random.default_rng(3).permutation(len(label))[:int(len(label) * min(1., .8 * count / inside))]
    d, near = cKDTree(atlas.P[voters]).query(atlas.P[k], k=count, distance_upper_bound=2.6 * sigma, workers=4)
    ok = np.isfinite(d)
    near = voters[np.where(ok, near, 0)]
    # A thin panel must not take votes from its own back.
    w = np.where(ok & ~fixed[near], np.exp(-.5 * (np.where(ok, d, 0.) / sigma)**2), 0.)
    w *= np.einsum('ij,ikj->ik', atlas.N[k], atlas.N[near]) > .2
    if only is not None:
        # The first pass painted its collar a little over the skin. Leaning towards cloth hides that.
        w *= np.where(np.isin(label[near], [names.index(q) for q in (HEAD, SKIN)]), .6, 1.)
    label = label.copy()
    rows = np.repeat(np.arange(len(k)), near.shape[1])
    for _ in range(rounds):
        votes = np.bincount(rows * len(names) + label[near].ravel(), w.ravel(), len(k) * len(names))
        label[k] = votes.reshape(len(k), -1).argmax(1)
    return label


INKS = np.array([(214, 90, 70), (80, 140, 214), (230, 190, 70), (110, 190, 110), (170, 110, 200), (240, 140, 60),
                 (90, 200, 200), (200, 90, 150), (150, 150, 80), (120, 120, 235), (190, 220, 120), (150, 90, 60),
                 (240, 170, 190), (70, 110, 90), (200, 200, 230), (100, 60, 110), (255, 240, 140), (60, 170, 140),
                 (230, 110, 230), (140, 200, 255)], 'f')


def hem_line(P, mask, bins=48):
    """Height of each masked texel above the lowest edge of its garment in the same direction."""
    z, angle = P[mask, 2], np.arctan2(P[mask, 0], -P[mask, 1])
    # Trousers and wraps have one hem for each leg.
    side = (P[mask, 0] > 0).astype('i') if np.quantile(z, .5) < .5 and bins == 48 else np.zeros(mask.sum(), 'i')
    b = np.clip(((angle + np.pi) / (2 * np.pi) * bins).astype('i'), 0, bins - 1) + bins * side
    low = np.full(2 * bins, np.nan)
    order = np.argsort(b, kind='stable')
    for k, g in zip(np.unique(b), np.split(z[order], np.flatnonzero(np.diff(b[order])) + 1)):
        low[k] = np.quantile(g, .004)
    low = np.where(np.isfinite(low), low, z.min())
    low = ndi.gaussian_filter1d(low.reshape(2, bins), .8, axis=1, mode='wrap').ravel()
    return np.maximum(z - low[b], 0.).astype('f')


def border(atlas, label, names, name, g):
    """A band sewn along the hem of `hem_of`, `width` millimetres deep. Seeds and areas elsewhere stay."""
    host, n = names.index(g['hem_of']), names.index(name)
    mask = (label == host) | (label == n)
    k = np.flatnonzero(mask)
    label = label.copy()
    label[k[hem_line(atlas.P, mask, 160) < g['width'] / 1000.]] = n
    return label


def square_off(atlas, label, names, name, drawn):
    """Lay the border between a cuff and its sleeve on one plane round each limb. What an area has drawn stays."""
    mesh, n = atlas.mesh, names.index(name)
    limb = mesh.limb[mesh.tri[atlas.tri, 0]]
    cloth = ~np.isin(label, [names.index(k) for k in (HAIR, HEAD, SKIN)])
    links = atlas.links()
    links = links[(label[links] == n).any(1) & (label[links[:, 0]] != label[links[:, 1]]) & cloth[links].all(1)]
    out = label.copy()
    for tail in ('_l', '_r'):
        for low, high, groups in (('hand', 'lowerarm', ('hand', 'lowerarm')), ('lowerarm', 'upperarm', ('upperarm',)),
                                  ('foot', 'calf', ('foot', 'calf')), ('calf', 'thigh', ('thigh',))):
            here = np.char.startswith(limb, groups[0]) & np.char.endswith(limb, tail)
            for g in groups[1:]:
                here |= np.char.startswith(limb, g) & np.char.endswith(limb, tail)
            a, b = (np.asarray(mesh.joint[k + tail][0], 'd') for k in (low, high))
            d = (b - a) / np.linalg.norm(b - a)
            e = np.cross(d, (0., 1., 0.))
            e /= np.linalg.norm(e)
            q = atlas.P - a
            t = q @ d
            x, y = q @ e, q @ np.cross(d, e)
            r = np.maximum(np.hypot(x, y), 1e-6)
            outer = (atlas.N @ e * x + atlas.N @ np.cross(d, e) * y) / r > .2
            use = links[(here & outer)[links].all(1)]
            if len(use) < 60:
                continue
            other = np.where(label[use[:, 0]] == n, label[use[:, 1]], label[use[:, 0]])
            host = np.bincount(other).argmax()
            k = use[other == host][:, 0]
            wave = lambda i: np.stack((np.ones(len(i)), x[i] / r[i], y[i] / r[i]), 1)
            good = np.ones(len(k), bool)
            for _ in range(4):
                fit = np.linalg.lstsq(wave(k[good]), t[k[good]], rcond=None)[0]
                off = abs(t[k] - wave(k) @ fit)
                good = off < max(1.5 * np.median(off), .003)
            near = np.flatnonzero(here & outer & ~drawn & np.isin(label, (n, host)))
            beyond = t[near] - wave(near) @ fit
            near, beyond = near[abs(beyond) < .030], beyond[abs(beyond) < .030]
            side = np.sign(np.sum(np.sign(beyond) * np.where(label[near] == n, 1, -1)))
            out[near] = np.where(beyond * side > 0, n, host)
    return out


def parts(i, size=1024):
    mesh = Mesh(i)
    atlas = Atlas(mesh, size)
    conf = settings(i)
    colour = atlas.take(smoothed_paint(mesh.p, size))
    mask = atlas.take(pinned(mesh.p, 'MSK', size))
    names, label, traced, drawn = segment(atlas, colour, mask, conf)
    thin = [k for k, g in conf['garments'].items() if g.get('thin')]
    label = round_off(atlas, label, names, thin)
    for name, g in conf['garments'].items():
        if 'round' in g:
            label = round_off(atlas, label, names, thin, g['round'] / 1000., 4, name)
        if g.get('straight', g.get('turned')):
            label = square_off(atlas, label, names, name, drawn)
        if 'hem_of' in g:
            label = border(atlas, label, names, name, g)
    # An outline traced by hand is exact. Rounding may not move it.
    return mesh, atlas, conf, names, np.where(traced >= 0, traced, label)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--size', type=int, default=1024)
    ap.add_argument('--zoom', nargs='+', default=[], metavar='VIEW:X0:Z0:X1:Z1', help='Close crops with a 5 cm grid')
    args = ap.parse_args()
    import surface_rim        # It reads this module
    for i in args.ids:
        mesh, atlas, conf, names, label = parts(i, args.size)
        flat = []
        for sheet, of in ((atlas, label), surface_rim.strip(mesh, atlas, label, names, conf)):
            ink = INKS[of % len(INKS)] / 255. * (of != names.index(HAIR))[:, None]
            paint = sheet.take(pinned(mesh.p, 'D', sheet.size, sheet is not atlas)).mean(1, keepdims=True)
            index = (sheet.image(np.clip(ink * (.45 + 1.1 * paint), 0, 1)) * 255).astype('uint8')
            grid = ndi.distance_transform_edt(sheet.at.reshape(sheet.size, -1) < 0, return_distances=False, return_indices=True)
            flat.append(index[tuple(grid)])
        dest = core.WORK / 'surface' / 'parts' / f'{i:02d}.jpg'
        if args.zoom:
            dest.parent.mkdir(parents=True, exist_ok=True)
            for k, text in enumerate(args.zoom):
                view, *box = text.split(':')
                picture(mesh, flat, view, 2400, .05, window=[float(b) for b in box]).save(dest.with_name(f'{i:02d}_{k}.jpg'))
        else:
            strip(mesh, flat, dest)
        print(i, ' '.join(f'{n}={np.mean(label == k):.3f}' for k, n in enumerate(names)))


if __name__ == '__main__':
    main()
