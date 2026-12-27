"""Hua Yan's working atlas: the painted eyes leave it and the stains on bare skin go. Python 3.12.

    python -B hero_maps.py

Starts from the pinned maps every time and writes Saved/ShuangjinR2/hero/maps. Only the four
Body maps change, and only on texels of bare skin. `Costume` marks cloth, metal, cords, chain
and ornaments on the pinned maps, and the stage stops if an edit reaches one of them. Places
come from cast/25/skin.json, in millimetres on the body or in units of the face chart.
"""
import shutil

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

import core
import face_chart as fc
import face_maps
import hero_core as hc
import hero_marks as hm

heal = core.first_pass('huayan_heal')
chains = core.first_pass('huayan_chains')
ease = fc.step
SIZE = hc.SIZE


class Skin(heal.Surface):
    """Every texel of the body atlas above `low`, with its place on the body in millimetres."""
    def __init__(self, d, low=1.28):
        v, slots = d['body_v'].astype('d'), hc.source_slots(d)
        tri = d['body_tri'].astype('i8')
        use = np.flatnonzero((d['body_slot'] == 0) & (v[tri][..., 2].max(1) > low))
        px = d['body_uv'][use].astype('d')*[SIZE, -SIZE] + [-.5, SIZE - .5]
        height = heal.relief(v, tri[d['body_slot'] == 0])
        rows = []
        for j, r, c, w in fc.raster(px, SIZE):
            f = use[j]
            rows.append((r*SIZE + c, np.einsum('ij,ijk->ik', w, v[tri[f]]*1000.), (height[tri[f]]*w).sum(1), f))
        key, p, h, f = (np.concatenate(q) for q in zip(*rows))
        order = np.argsort(key, kind='stable')
        key, p, h, f = key[order], p[order], h[order], f[order]
        first = np.r_[True, key[1:] != key[:-1]]
        group = np.cumsum(first) - 1
        far = np.linalg.norm(p - p[first][group], axis=1) > 5.
        self.shared = np.bincount(group, far) > 0
        self.key, self.p, self.height = key[first], p[first].astype('f'), h[first].astype('f')
        self.triangle = f[first]
        self.mat = slots[self.triangle]
        self.row, self.col = np.divmod(self.key, SIZE)


def surface(d):
    """The lookup depends on the pinned mesh alone, so it is kept."""
    path = hc.HERE / 'skin_texels.npz'
    names = ('key', 'p', 'height', 'triangle', 'mat', 'shared', 'row', 'col')
    if not path.is_file():
        s = Skin(d)
        np.savez(path, **{k: getattr(s, k) for k in names})
        return s
    s = object.__new__(Skin)
    with np.load(path) as data:
        for k in names:
            setattr(s, k, data[k])
    return s


def costume(s, maps, spots):
    """Texels above the chest that belong to outfit, jewellery and hair ornaments, from the pinned maps.

    A listed stray fleck is the only gold that does not count.
    """
    x, y, z = s.p.T
    metal = (maps['ORM'][:, 2] > 40) | (maps['MSK'][:, 2] > 40)
    stray = np.zeros(len(x), bool)
    for spot in spots:
        if spot.get('gold'):
            stray |= reach(s, spot) < 1.
    gold = metal & ~stray
    # The halter straps stand proud of the skin all the way up. Their gold leads to them.
    strap = (z < 1385.) & (abs(x) > 40.) & (abs(x) < 100.) & (abs(x) > 40. + .42*(1372. - z)) & (y < 40.)
    core = strap & (maps['ORM'][:, 2] > 60) & ~stray
    tube = strap & (s.height > .45) & heal.near(s.p, s.p[core], 4.)
    # Beside the straps `cords` also takes pale paint on level skin for a cord.
    cords = chains.cords(s) & ~stray & ~(strap & (s.height < .1))
    out = s.spread(gold, 2) | s.spread(tube, 2) | cords
    out |= (s.mat == hc.GOLD)
    part = s.part((-50., -200., 1500.), (50., -80., 1565.))
    lines = heal.strands(part[0], {t: maps[t][part[1]] for t in maps}, True)
    out[part[1][lines[1]]] = True
    out |= (z > 1500.) & (s.mat == hc.HAIR)             # coiffure and crown
    return out


def reach(s, spot):
    """Distance of every texel from a spot, 1 at its edge.

    A spot is a point or a line on a level picture of her: millimetres to the right and up, seen from
    `view` degrees round to her left, with a radius. Only the near side of the body counts.
    """
    turn = np.radians(spot.get('view', 0.))
    flat = np.column_stack((s.p[:, 0]*np.cos(turn) + s.p[:, 1]*np.sin(turn), s.p[:, 2]))
    deep = s.p[:, 1]*np.cos(turn) - s.p[:, 0]*np.sin(turn)
    line = np.atleast_2d(np.array(spot['at'], 'd'))
    size = np.broadcast_to(np.array(spot['radius'], 'd'), 2)
    best = np.full(len(s.p), 1e9)
    for a, b in zip(line, line[1:] if len(line) > 1 else line):
        d = (b - a)/size
        q = (flat - a)/size
        t = ((q@d)/max(d@d, 1e-12)).clip(0., 1.)
        best = np.minimum(best, np.linalg.norm(q - t[:, None]*d, axis=1))
    near = best < 12.
    front = np.percentile(deep[best < 1.], 3) if (best < 1.).any() else 0.
    return np.where(near & (deep < front + 30.), best, 1e9)


def mend(s, maps, spot, sound, free):
    """Fill one spot from sound skin round it. `keep` holds on to that share of the fine grain."""
    gap = reach(s, spot)
    soft = spot.get('soft', .35)
    ids = np.flatnonzero((gap < 1. + soft) & free)
    if not len(ids):
        raise ValueError(f'Nothing to mend at {spot}')
    amount = (ease(1. + soft, 1., gap[ids])*spot.get('amount', 1.))[:, None]
    size = float(np.mean(np.broadcast_to(np.array(spot['radius'], 'd'), 2)))
    ring = np.flatnonzero((gap > 1. + soft*.5) & (gap < 1. + soft + max(1.2, spot.get('wide', 9.)/size)) & sound)
    if 'from' in spot:                                  # sound skin between these two x only
        ring = ring[(s.p[ring, 0] > spot['from'][0]) & (s.p[ring, 0] < spot['from'][1])]
    if len(ring) < 200:
        raise ValueError(f'No sound skin beside {spot}')
    sigma = spot.get('sigma', max(2., .6*size))
    rgb = maps['D']
    aim, _ = heal.fill(s.p[ring], rgb[ring], s.p[ids], sigma)
    keep = spot.get('keep', 0.)
    if keep:
        own, _ = heal.fill(s.p[ids], rgb[ids], s.p[ids], spot.get('grain', 1.2), voxel=.4)
        aim = aim*(1. + (rgb[ids]/own.clip(8.) - 1.)*keep)
    else:
        aim = aim + heal.grain(s.p[ids])[:, None]*[1., 1.1, .9]
    rgb[ids] += (aim - rgb[ids])*amount
    for tag in ('ORM', 'MSK'):
        m = maps[tag]
        aim, _ = heal.fill(s.p[ring], m[ring], s.p[ids], sigma)
        m[ids] += (aim - m[ids])*amount
    if spot.get('flat', True):
        n = maps['N']
        n[ids] += ([127.5, 127.5, 255.] - n[ids])*amount*spot.get('smooth', .6)


class Chart:
    """The texels of the face with the interface of face_maps.Sheet."""
    def __init__(self, d, s, maps, free):
        use = np.flatnonzero(d['body_slot'] == 0)
        self.head = hm.head_of(d['body_v'], d['body_tri'][use], d['body_uv'][use], np.zeros(len(use), bool))
        hm.register(self.head)
        self.q = self.head.to_chart(s.p/1000.)
        x, y, deep = self.q.T
        self.ids = np.flatnonzero(free & (x > 40.) & (x < 216.) & (y > 52.) & (y < 240.) & (deep < 95.))
        self.s, self.store = s, maps

    def edit(self, tag, change):
        ids = self.ids
        self.store[tag][ids] = change(self.store[tag][ids], *self.q[ids].T)

    def view(self, sheets, size=2048):
        full = sheets['D'].copy()
        full[self.s.row, self.s.col] = self.store['D']
        return fc.front(self.head, (full, full), size)


def powder(chart, sheets, spots):
    """Soften torn edges of the painted eyeshadow. The liner is darker than `ink` and stays, unless `ink` is 0."""
    image, depth, _ = chart.view(sheets)
    k = len(image)/fc.UNITS
    y, x = (np.indices(image.shape[:2]) + .5)/k
    out = image.copy()
    for spot in spots:
        cx, cy, w, h = spot['at']
        a = np.radians(spot.get('turn', 0.))
        u, v = (x - cx)*np.cos(a) + (y - cy)*np.sin(a), -(x - cx)*np.sin(a) + (y - cy)*np.cos(a)
        mask = ease(1.15, .7, np.hypot(u/w, v/h))
        luma = out@face_maps.LUMA
        open_ = ease(spot.get('ink', 62.), spot.get('ink', 62.) + 22., gaussian_filter(luma, k*.25))
        if spot.get('ink', 62.) <= 0.:
            open_ = np.ones_like(luma)
        open_ *= ease(0., .8, clear_of_eyes(x, y))
        weight = open_ + 1e-4
        sigma = spot.get('sigma', 2.)*k
        soft = gaussian_filter(out*weight[..., None], (sigma, sigma, 0))/gaussian_filter(weight, sigma)[..., None]
        fine = out - gaussian_filter(out, (k*.35, k*.35, 0))
        fine *= ease(16., 8., abs(fine).max(-1))[..., None]            # pores stay, tears do not
        out += (soft + fine - out)*(mask*open_*spot.get('amount', 1.))[..., None]
    face_maps.lay(chart, 'D', out, image, depth)


def clear_of_eyes(x, y):
    """Distance above or below the painted opening in units, 0 inside."""
    out = np.full(x.shape, 99.)
    for side in range(2):
        t, _, top, low, _, _ = fc.contours(hm.I, side, x, y)
        near = (t > -.02) & (t < 1.02)
        out = np.where(near, np.minimum(out, np.maximum(-np.minimum(top, low), 0.)), out)
    return out


def liner(chart, amount):
    """The lids were painted wet right across the liner. Real water sits on the eye now, so the skin round it dries."""
    def dry(m, x, y, d):
        near = ease(9., 4., clear_of_eyes(x, y))
        m = m.copy()
        m[:, 1] *= 1. - near
        return m
    chart.edit('MSK', dry)

    def rough(m, x, y, d):
        gap = clear_of_eyes(x, y)
        near = ease(9., 4., gap)*ease(.05, .6, gap)
        m = m.copy()
        m[:, 1] += np.maximum(230. - m[:, 1], 0.)*near
        return m
    chart.edit('ORM', rough)

    def smoke(rgb, x, y, d):
        """The lid between liner and crease. On the source the lashes and a hollow lid kept it dark."""
        out = np.ones(len(x))
        for side in range(2):
            t, _, top, _, _, _ = fc.contours(hm.I, side, x, y)
            near = (t > -.12) & (t < 1.)
            up = ease(.6, 1.8, -top)*ease(5.4, 3.6, -top)
            out[near] = np.minimum(out, 1. - amount*up*ease(.93, .60, t))[near]
        return rgb*(1. - (1. - out[:, None])*[.92, 1., 1.])
    chart.edit('D', smoke)


def main():
    settings = core.settings(hm.I, 'skin')
    d = hc.dump()
    hc.MAPS.mkdir(parents=True, exist_ok=True)
    raw = {}
    for tag in hc.TAGS:
        with Image.open(hc.PINNED_MAPS / f'T_HuaYan_Body_{tag}.png') as im:
            raw[tag] = np.array(im)
    s = surface(d)
    pinned = {tag: raw[tag][s.row, s.col, :3] for tag in raw}
    maps = {tag: m.astype('f') for tag, m in pinned.items()}
    locked = costume(s, pinned, settings['mend'])
    hair = np.zeros(len(d['body_slot']), bool)
    hair[np.load(hc.PART)['hair']] = True
    free = ~locked & ~s.shared & (s.mat != hc.GOLD) & ~hair[s.triangle]
    # Sound skin has no metal and no highlight of a strap painted into it.
    sound = free & heal.plain(s, pinned) & (pinned['MSK'][:, 0] > 120) & (s.height < 1.2)
    bad = np.zeros(len(s.p), bool)
    for spot in settings['mend']:
        bad |= reach(s, spot) < 1. + .5*spot.get('soft', .35)
    for spot in settings['mend']:
        mend(s, maps, spot, sound & ~bad, free)
    sheets = {'D': raw['D'][..., :3].astype('f')}
    chart = Chart(d, s, maps, free)
    powder(chart, sheets, settings.get('powder', ()))
    face_maps.open_eyes(hm.I, chart, chart.view(sheets)[0])
    liner(chart, settings.get('smoke', 0.))
    y, x, near = heal.gutter(s)
    for tag, m in maps.items():
        new = np.rint(m.clip(0, 255)).astype('u1')
        moved = (new != pinned[tag]).any(1)
        if (moved & locked).any():
            raise ValueError(f'{int((moved & locked).sum())} costume texels changed in {tag}')
        out = raw[tag]
        out[s.row[moved], s.col[moved], :3] = new[moved]
        take = moved[near]
        out[y[take], x[take], :3] = new[near[take]]
        Image.fromarray(out).save(hc.MAPS / f'T_HuaYan_Body_{tag}.png', compress_level=4)
        print(f'{tag}: {int(moved.sum())} of {len(new)} texels above the chest changed', flush=True)
    np.savez_compressed(hc.HERE / 'locked_texels.npz', key=s.key[locked])


if __name__ == '__main__':
    main()
