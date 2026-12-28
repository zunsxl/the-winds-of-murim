"""Cloth, leather, metal and the skin of the limbs in each person's body maps.

    python -B bake.py --ids 24 --only surface_maps
    python -B surface_maps.py --ids 24 [--size 2048] [--out folder]     quick look

Garments, dyes and hand-placed corrections come from cast/<NN>/surface.json.
The paint of the first pass is read for its seams, marks and folds only. Dye,
wear and roughness are laid down afresh, so nothing keeps the old shadows.
"""
import argparse
from pathlib import Path
import time

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

import core
import surface_paint as paint
import surface_palette as palette
import surface_parts as parts
import surface_rim as rim
import surface_skin as skin
from surface_atlas import Atlas, Mesh
from surface_parts import HAIR, HEAD, SKIN, hexed, linear, pinned, srgb
from tiles import smooth

SIZE, LABELS, MASKS = 4096, 1536, 2048
GRAIN = core.WORK / 'surface' / 'grain'


class Clock:
    def __init__(self, i, loud):
        self.i, self.t, self.loud = i, time.time(), loud

    def __call__(self, what):
        now = time.time()
        if self.loud:
            print(f'  {self.i:02d} {what} {now - self.t:.1f} s', flush=True)
        self.t = now


def refine(coarse, label, fine, count):
    """Carry labels to the full map and round their stair-steps off."""
    n, s = coarse.size, coarse.size / fine.size
    grid = coarse.at.reshape(n, n)
    table = np.where(grid >= 0, label[np.maximum(grid, 0)], -1)
    index = ndi.distance_transform_edt(grid < 0, return_distances=False, return_indices=True)
    full = table[tuple(index)]
    x, y = (fine.col + .5) * s - .5, (fine.row + .5) * s - .5
    i, j = np.clip(np.rint(x).astype('i'), 0, n - 1), np.clip(np.rint(y).astype('i'), 0, n - 1)
    out = full[j, i].astype('i')
    same = ndi.minimum_filter(full, 5) == ndi.maximum_filter(full, 5)
    k = np.flatnonzero(~same[j, i])
    votes = np.zeros((len(k), count), 'f')
    rows = np.arange(len(k))
    for dj in range(-3, 4):
        for di in range(-3, 4):
            a, b = i[k] + di, j[k] + dj
            ok = (a >= 0) & (b >= 0) & (a < n) & (b < n)
            lab = np.where(ok, table[np.clip(b, 0, n - 1), np.clip(a, 0, n - 1)], -1)
            w = np.exp(-((a - x[k])**2 + (b - y[k])**2) / (2 * 1.25**2)).astype('f')
            w[lab < 0] = 0.
            votes[rows, np.maximum(lab, 0)] += w
    has = votes.sum(1) > 0
    out[k[has]] = votes[has].argmax(1)
    return out


def borders(atlas, label):
    """Points on the body where two labels meet, and the labels on both sides."""
    links = atlas.links()
    a, b = label[links[:, 0]], label[links[:, 1]]
    k = np.flatnonzero(a != b)
    p = (atlas.P[links[k, 0]] + atlas.P[links[k, 1]]) * .5
    if len(p) > 12:
        p = p[cKDTree(p).query(p, k=9, workers=4)[1]].mean(1)
    return p, a[k], b[k]


def neighbours(mesh):
    """Mean over the welded neighbours of each vertex, and the vertex normals."""
    e = np.unique(np.sort(np.concatenate([mesh.tri[:, [0, 1]], mesh.tri[:, [1, 2]], mesh.tri[:, [2, 0]]]), 1), axis=0)
    e = np.concatenate((e, e[:, ::-1]))
    n = len(mesh.v)
    count = np.maximum(np.bincount(e[:, 0], minlength=n), 1)
    mean = lambda q: np.stack([np.bincount(e[:, 0], q[e[:, 1], k], n) for k in range(q.shape[1])], 1) / count[:, None]
    normal = np.zeros((n, 3))
    np.add.at(normal, mesh.tri.ravel(), mesh.normal.reshape(-1, 3))
    return e, count, mean, normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)


def broad(mesh, near, rounds=40):
    """Vertex normals averaged over a hand's width."""
    _, _, mean, normal = near
    for _ in range(rounds):
        normal = .4 * normal + .6 * mean(normal)
    return normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)


def bumps(mesh, near, mask, least):
    """Middles of small round bumps such as sculpted rivets, on the vertices in mask."""
    normal = near[3]
    ids = np.flatnonzero(mask)
    tree = cKDTree(mesh.v)
    ring = tree.query_ball_point(mesh.v[ids], .014, workers=4)
    high = np.zeros(len(mesh.v))
    for k, r in zip(ids, ring):
        q = mesh.v[r] - mesh.v[k]
        d = np.linalg.norm(q, axis=1)
        far = (d > .008) & (normal[r] @ normal[k] > .2)
        if far.sum() < 6:
            continue
        # Height over the surroundings on opposite sides, so that a fold or a hem does not count.
        side = np.cross(normal[k], [.3, .5, .8])
        side /= np.linalg.norm(side)
        a = np.arctan2(q[far] @ np.cross(normal[k], side), q[far] @ side)
        drop = -(q[far] @ normal[k])
        sector = ((a + np.pi) / (2 * np.pi) * 6).astype('i').clip(0, 5)
        lows = [drop[sector == s].mean() for s in range(6) if (sector == s).any()]
        high[k] = np.sort(lows)[1] if len(lows) >= 5 else 0.
    out = []
    for k in np.argsort(-high):
        if high[k] < least:
            break
        if all(np.linalg.norm(mesh.v[k] - q) > .020 for q in out):
            out.append(mesh.v[k])
    return out


def curvature(mesh, near):
    """Bend of the surface at about a centimetre. Positive on ridges, -1 to 1."""
    e, count, mean, normal = near
    n, v = len(mesh.v), mesh.v
    v = .5 * v + .5 * mean(v)
    length = np.bincount(e[:, 0], np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)**2, n) / count
    bend = 2. * np.einsum('ij,ij->i', v - mean(v), normal) / np.maximum(length, 1e-9)
    for _ in range(3):
        bend = .5 * bend + .5 * mean(bend[:, None])[:, 0]
    return np.tanh(bend / 45.).astype('f')


def unstamp(image, tile, sigma):
    """Subtract the first pass's repeated weave by local regression."""
    top = sum(ndi.gaussian_filter(image[..., c] * tile[..., c], sigma) for c in range(tile.shape[2]))
    low = sum(ndi.gaussian_filter(tile[..., c]**2, sigma) for c in range(tile.shape[2]))
    a = np.clip(top / np.maximum(low, 1e-6), 0., 1.)
    out = image.copy()
    out[..., :tile.shape[2]] -= a[..., None] * tile
    return out


def old_weave(tag, size):
    im = Image.open(core.PINNED_STAGE / 'Textures' / f'T_SJ_Ramie_{tag}.png').convert('RGB')
    a = np.asarray(im, 'f')
    a = (a[..., :1] - 227.) / 13. if tag == 'D' else a[..., :2] / 127.5 - 1.
    a = np.tile(a, (4, 4, 1))
    if a.shape[0] != size:
        a = np.stack([np.asarray(Image.fromarray(a[..., c]).resize((size, size), Image.BILINEAR))
                      for c in range(a.shape[2])], -1)
    return a


def resize(a, size, how=Image.LANCZOS):
    if a.shape[0] == size:
        return a
    return np.stack([np.asarray(Image.fromarray(a[..., c]).resize((size, size), how)) for c in range(a.shape[2])], -1)


def bands(p, atlas, label, count):
    """Small marks and fold shading left in the old paint, as log brightness."""
    size = atlas.size
    d = pinned(p, 'D')
    d = unstamp(d, old_weave('D', d.shape[0]) * 1.64 / 255., 9 * d.shape[0] / 2048)
    value = np.log(np.maximum(resize(linear(np.clip(d, 0, 1)) @ np.array([.2126, .7152, .0722], 'f')[:, None],
                                     size)[..., 0], 0) + .003)
    lum = atlas.take(value)
    mean = np.bincount(label, lum, count) / np.maximum(np.bincount(label, minlength=count), 1)
    lum = (lum - mean[label]).astype('f')
    inside = atlas.image(np.ones(len(lum), 'f'))
    texel = float(np.median(atlas.mm))
    def low(mm):
        s = mm / texel
        k = max(1, int(s / 3))
        a, b = atlas.image(lum), inside
        if k > 1:      # A wide blur does not need every texel.
            m = size // k * k
            cut = lambda q: q[:m, :m].reshape(m // k, k, m // k, k).mean((1, 3))
            a, b = cut(a), cut(b)
        top, bottom = ndi.gaussian_filter(a, s / k), ndi.gaussian_filter(b, s / k)
        out = top / np.maximum(bottom, 1e-3)
        if k > 1:
            out = np.asarray(Image.fromarray(out).resize((size, size), Image.BICUBIC))
        return atlas.take(out)
    small, wide = low(3.2), low(17.)
    fine = lum - small
    fine = np.sign(fine) * np.maximum(abs(fine) - .07, 0.)
    return fine, np.tanh((small - wide) / .8) * .8


def spot(rays, atlas, text):
    """The body point under one spot in a flat view, with its texel."""
    view, x, z, *rest = text.split()
    k = parts.texels(atlas, *rays.look(view, np.array([[float(x), float(z)]])))
    if not len(k):
        k = parts.texels(atlas, *rays.look(view, np.array([[float(x) + .002, float(z)], [float(x), float(z) + .002]])))
    return (int(k[0]) if len(k) else None), [float(r) for r in rest]


def neighbour_gaps(P, n, layer, where, one, two):
    """Millimetres from texels of garment n to the nearest garment over it and under it, 99 where none is near."""
    near = {}
    for side, test in (('over', np.greater), ('under', np.less)):
        hit = ((one == n) & test(layer[n], layer[two])) | ((two == n) & test(layer[n], layer[one]))
        near[side] = np.full(len(P), 99., 'f')
        if hit.any():
            d, _ = cKDTree(where[hit]).query(P, distance_upper_bound=.04 if side == 'over' else .02, workers=4)
            near[side] = np.where(np.isfinite(d), d * 1000., 99.).astype('f')
    return near


def rubbed(P, atlas, rubs):
    """How much each texel is rubbed by the places that conf names, 0 to 1."""
    rub = np.zeros(len(P), 'f')
    for at, rest in rubs:
        if at is not None:
            radius, power = (rest + [.05, .6])[:2] if len(rest) < 2 else rest[:2]
            rub = np.maximum(rub, power * np.exp(-(np.linalg.norm(P - atlas.P[at], axis=1) / radius)**2))
    return rub


def set_studs(label, s, own, mesh, near_by, made, place, yarn, loud):
    """Paint the studs that the first sculpt had on these triangles. s: the row `studs` of the garment."""
    here = np.zeros(len(mesh.v), bool)
    here[mesh.tri[own]] = True
    low, high = s.get('between', (0., 3.))
    here &= (mesh.v[:, 2] > low) & (mesh.v[:, 2] < high)
    heads = bumps(mesh, near_by, here, s.get('least', 1.4) / 1000.)
    if loud:
        print(f'  {label} has {len(heads)} studs')
    for m, at in enumerate(heads):
        paint.stud(made, place, yarn, hexed(s['dye']), at, s.get('radius', 6.), m)


def compose(p, size=SIZE, loud=False):
    clock = Clock(p.i, loud)
    mesh, coarse, conf, names, label = parts.parts(p.i, LABELS)
    garments, count = conf['garments'], len(names)
    clock('garments')
    triangle = parts.by_triangle(coarse, label, count)
    detail = parts.grain(mesh, triangle[mesh.body], names, conf)
    GRAIN.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(GRAIN / f'{p.i:02d}.npz', uv=mesh.uv[mesh.body], detail=detail[mesh.body] * 10.)
    clock('grain')
    atlas = Atlas(mesh, size)
    fine_label = refine(coarse, label, atlas, count)
    clock('atlas')
    fine, fold = bands(p, atlas, fine_label, count)
    clock('old paint')
    uv = atlas.blend(detail).astype('f') * 1000.
    near_by = neighbours(mesh)
    ridge = atlas.blend(curvature(mesh, near_by)[mesh.tri]).astype('f')
    wide = atlas.blend(broad(mesh, near_by)[mesh.tri]).astype('f')
    ao = np.clip((atlas.take(resize(pinned(p, 'ORM'), size, Image.BILINEAR)[..., 0]) - .262) / .738, 0, 1)
    where, one, two = borders(coarse, label)
    layer = np.array([garments[n].get('layer', 1) if n in garments else {HAIR: 30, HEAD: 0, SKIN: 0}[n] for n in names])
    clock('fields')
    colour = np.zeros((len(atlas.texel), 3), 'f')
    rough, metal, shade = (np.zeros(len(atlas.texel), 'f') for _ in range(3))
    height = np.zeros(len(atlas.texel), 'f')
    weave = np.zeros((len(atlas.texel), 4), 'f')
    calm = np.ones(len(atlas.texel), 'f')
    rays = parts.Rays(mesh)
    yarn = paint.Yarn('body')
    rubs = [spot(rays, atlas, t) for t in conf.get('rubs', ())]
    for n, (name, g) in enumerate(garments.items()):
        k = np.flatnonzero(fine_label == n)
        if not len(k):
            print(f'  {p.i:02d} {name} has no texels')
            continue
        P = atlas.P[k]
        near = neighbour_gaps(P, n, layer, where, one, two)
        rub = rubbed(P, atlas, rubs)
        bolt = paint.bolt(n)
        place = paint.Place(P, atlas.N[k], wide[k], uv[k, 0] + bolt[0], uv[k, 1] + bolt[1], ao[k], ridge[k], near['over'], near['under'],
                            parts.hem_line(atlas.P, fine_label == n), fine[k], rub.astype('f'))
        kind = g['material']
        dye = palette.lifted(hexed(g['dye']), kind, {**conf, **g})
        painter = paint.PATTERNS[g['pattern']] if 'pattern' in g else paint.PAINTERS[kind]
        made = painter(kind, dye, place, yarn, g)
        for m, text in enumerate(g.get('patches', ())):
            at, rest = spot(rays, atlas, text)
            if at is None or fine_label[at] != n:
                print(f'  {p.i:02d} {name} patch "{text}" is off the garment')
                continue
            w, h, angle, tint = rest[0] * 1000, rest[1] * 1000, rest[2], rest[3]
            paint.patch(made, place, yarn, dye * tint, (uv[at, 0] + bolt[0], uv[at, 1] + bolt[1], w, h, angle), m + 1)
        if 'studs' in g:
            set_studs(f'{p.i:02d} {name}', g['studs'], (triangle == n) & mesh.body, mesh, near_by, made, place, yarn, loud)
        # The shared tiles darken a dye by their own mean. The body follows them.
        colour[k], rough[k], metal[k] = made.colour * paint.KINDS[kind].get('depth', .72), made.rough, made.metal
        rough[k] += g.get('rough', 0.)
        calm[k] = g.get('calm', .35 if g.get('pattern') == 'lamellar' else .7 if kind in ('iron', 'bronze') else 1.)
        shade[k], height[k] = made.ao, made.height + .9 * fold[k] * paint.KINDS[kind]['fold'] * g.get('fold', 1.)
        weave[k] = np.array(paint.KINDS[kind]['cls'], 'f')
        if 'covered' in made.notes:
            weave[k] *= (1. - np.clip(made.notes['covered'], 0, 1))[:, None]
    clock('materials')
    flesh = np.ones(len(atlas.texel), 'f')
    k = np.flatnonzero(fine_label == names.index(SKIN))
    if len(k):
        hit = (one == names.index(SKIN)) | (two == names.index(SKIN))
        cuff = cKDTree(where[hit]).query(atlas.P[k], distance_upper_bound=.03, workers=4)[0] * 1000. if hit.any() else np.full(len(k), 99.)
        cuff = np.minimum(cuff, 99.)
        made = skin.limbs(p, mesh, atlas, k, ao[k], (uv[k, 0], uv[k, 1]), yarn, conf.get('skin', {}), cuff)
        # The old normals are torn where the first sculpt ran a limb into its sleeve.
        calm[k] = (.2 + .8 * paint.smooth(5., 24., cuff)) * made.notes['calm']
        # Relief of the first sculpt that is still on bare skin: balls in the bind pose, [x, y, z, radius], in metres.
        for *middle, radius in conf.get('skin', {}).get('plain', ()):
            calm[k] *= paint.smooth(.75 * radius, radius, np.linalg.norm(atlas.P[k] - middle, axis=1))
        colour[k], rough[k], shade[k], height[k] = made.colour, made.rough, made.ao, made.height
        flesh[k] = made.notes['skin']
    clock('skin')
    mine = ~np.isin(fine_label, (names.index(HAIR), names.index(HEAD)))
    return dict(p=p, conf=conf, mesh=mesh, atlas=atlas, names=names, label=fine_label, mine=mine, colour=colour,
                rough=rough, metal=metal, shade=shade, height=height, weave=weave, calm=calm, flesh=flesh, ao=ao, clock=clock,
                uv=uv, yarn=yarn, detail=detail, coarse=coarse, coarse_label=label)


def current(p, tag):
    return np.asarray(Image.open(core.map_path(p, tag)).convert('RGB'), 'f') / 255.


def write(made, folder):
    p, atlas, mine, clock = made['p'], made['atlas'], made['mine'], made['clock']
    size = atlas.size
    folder.mkdir(parents=True, exist_ok=True)
    gap = ndi.distance_transform_edt(atlas.at.reshape(size, size) < 0, return_distances=False, return_indices=True)
    padded = lambda a: a[tuple(gap)]
    def save(tag, a):
        a = np.rint(np.clip(a, 0, 1) * 255).astype('uint8')
        Image.fromarray(a).save(folder / core.map_path(p, tag).name, compress_level=3)
    base = resize(current(p, 'D'), size)
    flat = base.reshape(-1, 3)
    flat[atlas.texel[mine]] = srgb(made['colour'][mine])
    if 'nape' in made['conf'].get('skin', {}):
        head = made['label'] == made['names'].index(HEAD)
        k, tan = skin.nape(p, made['mesh'], atlas, head, linear(flat[atlas.texel]), made['conf']['skin']['nape'])
        flat[atlas.texel[k]] = srgb(tan)
    save('D', padded(base))
    clock('D')
    orm = resize(current(p, 'ORM'), size, Image.BILINEAR)
    flat = orm.reshape(-1, 3)
    occlusion = np.clip(.22 + .78 * made['ao'], 0, 1) * np.clip(made['shade'], 0, 1)
    flat[atlas.texel[mine]] = np.stack((occlusion, np.clip(made['rough'], .16, .97), made['metal']), 1)[mine]
    save('ORM', padded(orm))
    clock('ORM')
    now, first = (current(p, 'N') * 2 - 1), (pinned(p, 'N') * 2 - 1)
    plain = resize(unstamp(first, old_weave('N', first.shape[0]), 9), size)
    normal = resize(now, size)
    h = padded(atlas.image(made['height']))
    dx, dy = np.zeros_like(h), np.zeros_like(h)
    dx[:, 1:-1] = np.clip(h[:, 2:], -9, 9) - np.clip(h[:, :-2], -9, 9)
    dy[1:-1] = h[2:] - h[:-2]
    k = atlas.texel[mine]
    n = plain.reshape(-1, 3)[k]
    n /= np.maximum(n[:, 2:], .2)
    n[:, :2] *= made['calm'][mine, None]
    per = .5 / np.maximum(atlas.mm[mine], .1)
    n[:, 0] -= np.clip(dx.ravel()[k] * per, -1.3, 1.3)
    n[:, 1] += np.clip(dy.ravel()[k] * per, -1.3, 1.3)
    n[:, 2] = 1.
    normal.reshape(-1, 3)[k] = n
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-6)
    save('N', padded(normal) * .5 + .5)
    clock('N')
    names, label = made['names'], made['label']
    msk = resize(current(p, 'MSK'), size, Image.BILINEAR)
    flat = msk.reshape(-1, 3)
    flat[atlas.texel[mine]] = 0.
    k = label == names.index(SKIN)
    flat[atlas.texel[k], 0] = made['flesh'][k]
    small = min(MASKS, size)
    save('MSK', resize(padded(msk), small, Image.BOX))
    cls = resize(padded(atlas.image(made['weave'])), small, Image.BOX)
    # Unreal rewrites the colour under a fully clear alpha on import, so alpha never reaches zero.
    cls[..., 3] = np.maximum(cls[..., 3], 1 / 255)
    save('CLS', cls)
    clock('masks')
    rim.bake(made, folder)
    clock('strip in the face map')


def bake(p):
    if not core.settings(p.i, 'surface').get('garments'):
        print(f'{p.i:02d} has no garments in surface.json yet. The pinned cloth stays.')
        return
    write(compose(p), core.MAPS / p.key)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--size', type=int, default=SIZE)
    ap.add_argument('--out', type=Path, help='Write here and leave the shared maps alone')
    args = ap.parse_args()
    for i in args.ids:
        p = core.person(i)
        core.seed_maps(p)
        write(compose(p, args.size, True), (args.out / p.key) if args.out else core.MAPS / p.key)


if __name__ == '__main__':
    main()
