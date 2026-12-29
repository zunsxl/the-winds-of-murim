"""Cloth that the face texture covers: the strip of a hat, headband or scarf at the brow. Python 3.12.

The face slot ends in a row of triangles, so the front edge of a hat lies in
two textures. Labels run on over that seam here, and the painter of the garment
lays the same cloth on both sides. The face slot has no Detail tiles, so the
thread goes into the maps themselves. Skin, brows and beard stay as Face left them.
"""
import json

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

import core
import surface_paint as paint
import surface_palette as palette
import surface_parts as parts
from surface_atlas import Atlas
from surface_parts import HEAD, PROTECTED, SKIN, hexed, lab, linear, pinned, srgb
from tiles import smooth

COARSE = 1024
WEAVES, SHADE = ('Hemp', 'Silk', 'Leather', 'Quilt'), .8      # As in surface.body
REACH = .045                                                 # metres from the seam that cloth may run


def strip(mesh, atlas, label, names, conf):
    """Label of each coarse face texel. HEAD wherever the face is not covered by cloth."""
    face = Atlas(mesh, COARSE, slot=1)
    head = names.index(HEAD)
    out = np.full(len(face.texel), head, 'i')
    cloth = ~np.isin(label, [names.index(n) for n in (*PROTECTED, SKIN) if n in names])
    if not cloth.any():
        return face, out
    far, _ = cKDTree(atlas.P[cloth]).query(face.P, distance_upper_bound=REACH, workers=4)
    beside, k = cKDTree(atlas.P).query(face.P, distance_upper_bound=.0012, workers=4)
    seed = np.full(len(face.texel), -1, 'i')
    red = face.take(pinned(mesh.p, 'MSK', COARSE, True)[..., 0])
    if conf.get('reserved', {}).get(HEAD, {}).get('auto', True):
        seed[(red > .95) & (far > .005)] = head
    seed[~np.isfinite(far)] = head
    on = np.isfinite(beside)
    seed[on] = label[k[on]]
    rim = np.isin(seed, np.unique(label[cloth]))
    if not rim.any():
        return face, out
    colour = lab(linear(face.take(pinned(mesh.p, 'D', COARSE, True)))) * (.55, 1.25, 1.25)
    # The first mask fades out below a hat. There the colour tells skin from cloth.
    off = lambda known: np.linalg.norm(colour - np.median(colour[known], 0), axis=1)
    seed[(seed < 0) & (far > .002) & (off(red > .95) < .25 * off(rim))] = head
    rays = parts.Rays(mesh)
    rays.slot = 1
    for name, g in {**conf['garments'], **conf.get('reserved', {})}.items():
        for text in g.get('seeds', ()):
            if not text.startswith(('at ', 'back ')):
                for view, pts in parts.strokes(text, g.get('mirror', False)):
                    seed[parts.texels(face, *rays.line(view, pts))] = names.index(name)
    out = parts.spread(face, colour, seed)
    for name, g in conf['garments'].items():
        if 'brow' in g:
            out[(out == names.index(name)) & (face.P[:, 2] < g['brow'])] = head
    return face, out


def slope_of(mesh, tri, uv, size):
    """Change of `uv` per metre along the surface, for some triangles. `uv` has one row per corner."""
    a, b, c = np.moveaxis(mesh.v[mesh.tri[tri]].astype('d'), 1, 0)
    edge = np.stack((b - a, c - a), 1)
    step = np.stack((uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]), 1) * size
    return np.einsum('ijk,ikl->ijl', np.linalg.pinv(edge), step)         # metres in, units of uv out


def bake(made, folder):
    p, conf, names, mesh, body = (made[k] for k in ('p', 'conf', 'names', 'mesh', 'atlas'))
    label, garments = made['label'], conf['garments']
    face, coarse = strip(mesh, made['coarse'], made['coarse_label'], names, conf)
    count = np.bincount(coarse, minlength=len(names))
    found = [n for n, name in enumerate(names) if name in garments and count[n] > 30]
    if not found:
        return []
    with Image.open(core.map_path(p, 'D', True)) as image:
        size = image.width
    full = Atlas(mesh, size, slot=1)
    gap = ndi.distance_transform_edt(face.at.reshape(COARSE, -1) < 0, return_distances=False, return_indices=True)
    # About 1.5 mm, which straightens the edge of the cloth without moving it.
    lift = lambda a: np.asarray(Image.fromarray(ndi.gaussian_filter(face.image(a.astype('f'))[tuple(gap)], 5.)).resize((size, size), Image.BICUBIC))
    share = np.stack([full.take(lift(coarse == n)) for n in found], 1)
    cover = smooth(.45, .55, share.sum(1))
    pick = np.flatnonzero(cover > 0)
    which = share[pick].argmax(1)
    # Distance to the bare skin, from the crisp edge of the cloth.
    solid = full.image((cover > .5).astype('f')) + (full.at.reshape(size, size) < 0)
    texel = float(np.median(full.mm))
    edge = full.take(ndi.distance_transform_edt(solid > 0) * texel)
    tag = lambda t: np.asarray(Image.open(core.map_path(p, t, True)).convert('RGB').resize((size, size)), 'f') / 255.
    old = {t: pinned(p, t, size, True) for t in ('D', 'N', 'ORM')}
    light = np.log(np.maximum(linear(old['D']) @ np.array([.2126, .7152, .0722], 'f'), 0.) + .003)
    keep = full.image((cover > .9).astype('f'))
    soft = lambda a, mm: ndi.gaussian_filter(a * keep, mm / texel) / np.maximum(ndi.gaussian_filter(keep, mm / texel), .02)
    fine = light - soft(light, 3.2)
    fine = full.take(np.sign(fine) * np.maximum(abs(fine) - .07, 0.))
    ao = np.clip((full.take(old['ORM'][..., 0]) - .262) / .738, 0, 1)
    info = json.loads((core.MAPS / 'tiles.json').read_text())
    layers = {t: tag(t).reshape(-1, 3).copy() for t in ('D', 'N', 'ORM', 'MSK')}
    height = np.zeros(len(full.texel), 'f')
    tilt = np.zeros((len(full.texel), 2), 'f')
    calm = np.ones(len(full.texel), 'f')
    colour, orm = np.zeros((len(full.texel), 3), 'f'), np.zeros((len(full.texel), 3), 'f')
    detail = made['detail'] * 1000.
    for m, n in enumerate(found):
        g, k = garments[names[n]], pick[which == m]
        kind = g['material']
        near = np.flatnonzero(label == n)[::7]
        q = near[cKDTree(body.P[near]).query(full.P[k], workers=4)[1]]
        # The thread goes on in the plane of the nearest triangle of the body.
        run = slope_of(mesh, body.tri[q], detail[body.tri[q]], 1.)
        u, v = (made['uv'][q] + np.einsum('ij,ijk->ik', (full.P[k] - body.P[q]).astype('d'), run)).T
        bolt = paint.bolt(n)
        both = np.r_[body.P[near], full.P[k]]
        drop = parts.hem_line(both, np.ones(len(both), bool))[len(near):]
        blank = np.zeros(len(k), 'f')
        place = paint.Place(full.P[k], full.N[k], full.N[k], (u + bolt[0]).astype('f'), (v + bolt[1]).astype('f'), ao[k], blank, edge[k],
                            blank + 99., drop, fine[k], blank)
        painter = paint.PATTERNS[g['pattern']] if 'pattern' in g else paint.PAINTERS[kind]
        done = painter(kind, palette.lifted(hexed(g['dye']), kind, {**conf, **g}), place, made['yarn'], g)
        c, rough = done.colour * paint.KINDS[kind].get('depth', .72), done.rough + g.get('rough', 0.)
        # Lines of thread per texel of this map, to turn the slope of the tile.
        along = slope_of(mesh, full.tri[k], mesh.uv[full.tri[k]] * [1., -1.], size)
        turn = np.einsum('ijk,ijl->ikl', np.linalg.pinv(along).transpose(0, 2, 1), run / 1000.)
        turn /= np.maximum(np.linalg.norm(turn, axis=2, keepdims=True), 1e-9)
        shade = np.zeros(len(k), 'f')
        for name, w in zip(WEAVES, paint.KINDS[kind]['cls']):
            if not w:
                continue
            row = info[name]
            here = lambda t: sample(core.MAPS / f'T_SJ2_{name}_{t}.png', u / 1000. / row['width_m'], v / 1000. / row['width_m'])
            shade += w * SHADE * (linear(here('D')[:, 1]) / row['mean_linear'][1] - 1.)
            rough = rough + w * (here('ORM')[:, 1] - row['mean_rough'])
            tilt[k] += w * np.einsum('ikl,il->ik', turn, (here('N')[:, :2] * 2. - 1.) * [1., 1.])
        colour[k] = c * (1. + shade)[:, None]
        orm[k] = np.stack(((.22 + .78 * ao[k]) * done.ao, np.clip(rough, .16, .97), done.metal), 1)
        height[k] = done.height
        calm[k] = g.get('calm', 1.)
    w = cover[pick, None]
    at = full.texel[pick]
    put = lambda t, value: layers[t].__setitem__(at, layers[t][at] * (1. - w) + value * w)
    put('D', srgb(colour[pick]))
    put('ORM', orm[pick])
    put('MSK', 0.)
    h = full.image(height)[tuple(ndi.distance_transform_edt(full.at.reshape(size, size) < 0, return_distances=False, return_indices=True))]
    dy, dx = np.gradient(h)
    per = 1. / np.maximum(full.mm[pick], .05)
    flat = old['N'].reshape(-1, 3)[at] * 2. - 1.
    flat = flat[:, :2] / np.maximum(flat[:, 2:], .2) * calm[pick, None]
    flat[:, 0] += tilt[pick, 0] - np.clip(dx.ravel()[at] * per, -1.3, 1.3)
    flat[:, 1] += -tilt[pick, 1] + np.clip(dy.ravel()[at] * per, -1.3, 1.3)
    flat = np.concatenate((flat, np.ones((len(at), 1), 'f')), 1)
    put('N', flat / np.linalg.norm(flat, axis=1, keepdims=True) * .5 + .5)
    pad = ndi.distance_transform_edt(full.at.reshape(size, size) < 0, return_distances=False, return_indices=True)
    folder.mkdir(parents=True, exist_ok=True)
    for t, a in layers.items():
        path = core.map_path(p, t, True)
        first = Image.open(path)
        done = np.rint(np.clip(a.reshape(size, size, 3), 0, 1) * 255).astype('uint8')
        # Only the cloth and the gutter beside it change.
        touched = np.zeros(size * size, bool)
        touched[at] = True
        touched = touched.reshape(size, size)[tuple(pad)]
        keep_ = np.asarray(first.convert(first.mode)).copy()
        if first.size != (size, size):
            keep_ = np.asarray(first.resize((size, size))).copy()
        keep_[..., :3][touched] = done[tuple(pad)][touched]
        Image.fromarray(keep_, first.mode).save(folder / path.name, compress_level=3)
    return [names[n] for n in found]


def sample(path, u, v):
    """A tile at repeating coordinates, V upward, bilinear."""
    a = np.asarray(Image.open(path).convert('RGB'), 'f') / 255.
    n = a.shape[0]
    x, y = (u % 1.) * n - .5, (1. - v % 1.) * n - .5
    i, j = np.floor(x).astype('i'), np.floor(y).astype('i')
    s, t = (x - i)[:, None].astype('f'), (y - j)[:, None].astype('f')
    get = lambda dj, di: a[(j + dj) % n, (i + di) % n]
    return (get(0, 0) * (1 - s) + get(0, 1) * s) * (1 - t) + (get(1, 0) * (1 - s) + get(1, 1) * s) * t
