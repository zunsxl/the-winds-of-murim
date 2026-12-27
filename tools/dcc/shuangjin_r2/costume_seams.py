"""Quiet UV borders on sewn garments.

The cloth material lays a large fold tile over the weave, read through the same UVs. At a border between two panels that
tile jumps to another place: both sides tilt differently, and a low light draws the border as a toothed step. The material
lays no folds where U is negative. So the faces near a border move to negative U by whole tiles: threads and tone run on,
only the folds end, and they end along a line where they are flat anyway.
"""
import heapq
import json
from math import gcd

import bpy
import numpy as np

import core
import strip

LARGE, KINDS = 'Drape', ('shell',)
FACE = .02                  # metres: narrow strips of a turned edge are no panel


def period(tile):
    """Detail units (10 cm) after which both the weave and the fold tile stand where they stood."""
    sizes = json.loads((core.MAPS / 'tiles.json').read_text(encoding='utf-8'))
    a, b = (round(sizes[k]['width_m'] * 10000) for k in (tile, LARGE))
    return a * b // gcd(a, b) / 1000.


class Folds:
    """Tilt of the fold tile in degrees, as the material shows it."""

    def __init__(self, slope, steep, gain):
        image = bpy.data.images.load(str(core.MAPS / f'T_SJ2_{LARGE}_N.png'), check_existing=True)
        image.colorspace_settings.name = 'Non-Color'
        self.wide, self.high = image.size
        pixels = np.empty(self.wide * self.high * 4, 'f')
        image.pixels.foreach_get(pixels)
        n = pixels.reshape(self.high, self.wide, 4)[..., :3] * 2. - 1.
        tilt = np.linalg.norm(n[..., :2], axis=-1) * slope / np.maximum(1. + slope * (n[..., 2] - 1.), .2)
        tilt = np.where(tilt < steep, tilt, steep + gain * (1. - np.exp(-(tilt - steep) / gain)))
        self.tilt = np.degrees(np.arctan(tilt))
        self.width = json.loads((core.MAPS / 'tiles.json').read_text(encoding='utf-8'))[LARGE]['width_m'] * 10.

    def at(self, detail):
        x = ((detail[..., 0] / self.width) % 1. * self.wide).astype(int) % self.wide
        y = ((detail[..., 1] / self.width) % 1. * self.high).astype(int) % self.high
        return self.tilt[y, x]


def part(near, far, a, b, steep, count):
    """Give every face to `near` or `far`, over the steepest edges first, so that the line between them stays as flat as it can."""
    side = np.zeros(count, 'i1')
    order = np.argsort(np.r_[a, b], kind='stable')
    other, cost = np.r_[b, a][order], np.r_[steep, steep][order]
    start = np.searchsorted(np.r_[a, b][order], np.arange(count + 1))
    heap = [(-1e9, int(k), s) for ids, s in ((near, 1), (far, -1)) for k in ids]
    heapq.heapify(heap)
    while heap:
        _, k, s = heapq.heappop(heap)
        if side[k]:
            continue
        side[k] = s
        for j in range(start[k], start[k + 1]):
            if not side[other[j]]:
                heapq.heappush(heap, (-float(cost[j]), int(other[j]), s))
    return side > 0


def distances(near, a, b, step, count, reach):
    """Metres from the middle of the nearest face in `near`, from face to face."""
    far = np.full(count, np.inf)
    far[near] = 0.
    for _ in range(400):
        new = far.copy()
        np.minimum.at(new, a, far[b] + step)
        np.minimum.at(new, b, far[a] + step)
        if np.array_equal(new, far) or new[np.isfinite(new)].max() > 4. * reach:
            return new
        far = new
    return far


CALM, STEEPEST, ENOUGH = 6., 14., 21.      # degrees on nine tenths of the line and at its worst place that no light shows; above
                                           # the third on nine tenths a panel lies without folds


def lay(near, a, b, ends, long, step, area, relief, rng, reaches=(.05, .07, .09, .12), tries=80):
    """Find where one panel lies best on the fold tile, and which of its faces stay without folds.

    near: faces at a border. a and b: the two faces of every inner edge. ends: the UVs of its two points, in Detail units.
    long: its length, step: the way between the middles of the two faces, area: of every face. Any place on the tile is as
    good as another, so the one is taken where much of the cloth keeps its folds and they still end on a flat line. Returns the shift, the faces without folds and the tilt
    along the line, or None for the faces when no place is calm enough.
    """
    count = len(area)
    gap = distances(near, a, b, step, count, max(reaches))
    t = np.linspace(.1, .9, 5)[:, None, None]
    along = ends[:, 0] * (1. - t) + ends[:, 1] * t
    best = None
    places = np.concatenate((np.zeros((1, 2)), rng.uniform(0., relief.width, (tries - 1, 2))))
    for reach in reaches:
        far = np.flatnonzero(gap > reach)
        if not len(far):
            break
        for place in places:
            rise = relief.at(along + place).max(axis=0)
            off = part(near, far, a, b, rise, count)
            line = off[a] != off[b]
            order = np.argsort(rise[line])
            run = np.cumsum(long[line][order])
            most = rise[line][order][np.searchsorted(run, .9 * run[-1])], rise[line].max()
            cost = area[off].sum() / area.sum() + (max(most[0] - CALM, 0.) / 8.) ** 2 + (max(most[1] - STEEPEST, 0.) / 16.) ** 2
            if best is None or cost < best[0]:
                best = cost, place, off, most
    if best is None or best[3][0] > ENOUGH:
        return np.zeros(2), None, best[3] if best else (0., 0.)
    return best[1], best[2], best[3]


def hush(obj, folds):
    """End the folds near the borders between the panels of every shell. folds: surface.FOLDS, STEEP and GAIN.

    Call it after surface.cut(), which gives each piece its place on the bolt.
    """
    table, steep, gain = folds
    mesh = obj.data
    if 'hushed' in mesh or 'Detail' not in mesh.uv_layers or 'kinds' not in obj:
        return
    names, kinds = json.loads(obj['pieces']), json.loads(obj['kinds'])
    count, slot = np.empty(len(mesh.polygons), 'i'), np.empty(len(mesh.polygons), 'i')
    mesh.polygons.foreach_get('loop_total', count)
    mesh.polygons.foreach_get('material_index', slot)
    corner, piece = np.empty(len(mesh.loops), 'i'), np.empty(len(mesh.vertices), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    mesh.attributes['Piece'].data.foreach_get('value', piece)
    uv, v, middle, area = (np.empty(n, 'f') for n in (2 * len(mesh.loops), 3 * len(mesh.vertices), 3 * len(count), len(count)))
    layer = mesh.uv_layers['Detail'].uv
    layer.foreach_get('vector', uv)
    mesh.vertices.foreach_get('co', v)
    mesh.polygons.foreach_get('center', middle)
    mesh.polygons.foreach_get('area', area)
    uv, v, middle = uv.reshape(-1, 2).astype('d'), v.reshape(-1, 3), middle.reshape(-1, 3)
    face, first = np.repeat(np.arange(len(count)), count), np.r_[0, np.cumsum(count)[:-1]]
    ahead = np.arange(len(corner)) + 1
    ahead[first + count - 1] = first
    for k in [k for k, kind in enumerate(kinds) if kind in KINDS]:
        mine = np.flatnonzero(piece[corner] == k)
        tile = mesh.materials[slot[face[mine[0]]]].name.removeprefix('M_SJ2_').split('.')[0]
        if tile not in table or table[tile][0] != LARGE or uv[mine, 0].min() < 0.:
            continue
        relief = Folds(table[tile][1], steep, gain)
        # Pairs of faces along every inner edge, with the UVs of both.
        ends = np.stack((corner[mine], corner[ahead[mine]]), axis=1)
        turned = ends[:, 0] > ends[:, 1]
        two = np.stack((np.where(turned, ahead[mine], mine), np.where(turned, mine, ahead[mine])), axis=1)
        order = np.lexsort((ends.max(axis=1), ends.min(axis=1)))
        low, high = ends.min(axis=1)[order], ends.max(axis=1)[order]
        pair = np.flatnonzero((low[1:] == low[:-1]) & (high[1:] == high[:-1]))
        p, q = two[order[pair]], two[order[pair + 1]]
        ids, own = np.unique(face[mine], return_inverse=True)
        place = np.full(len(count), -1)
        place[ids] = np.arange(len(ids))
        a, b = place[face[p[:, 0]]], place[face[q[:, 0]]]
        long = np.linalg.norm(v[corner[p[:, 0]]] - v[corner[p[:, 1]]], axis=1)
        border = np.abs(uv[p] - uv[q]).max(axis=(1, 2)) > 1e-4
        # The turned edges have narrow strips of their own. A hem ends the cloth, so nothing jumps there for the eye.
        flat = np.zeros(len(ids))
        np.add.at(flat, own, uv[mine, 0] * uv[ahead[mine], 1] - uv[ahead[mine], 0] * uv[mine, 1])
        hem = np.abs(flat) / 2. > 3. * area[ids] * 100.
        sewn = border & ~hem[a] & ~hem[b]
        near = np.unique(np.r_[a[sewn], b[sewn]])
        if not len(near):
            continue
        ends, a, b, long = np.stack((uv[p[:, 0]], uv[p[:, 1]]), axis=1)[~border], a[~border], b[~border], long[~border]
        step = np.linalg.norm(middle[ids[a]] - middle[ids[b]], axis=1)
        panel = strip.islands(len(ids), np.stack((a, b, b), axis=1))
        rng, plain, said = np.random.default_rng(24), np.zeros(len(ids), bool), []
        whole = period(tile)
        for q in np.unique(panel[near]):
            some = np.flatnonzero(panel == q)
            spot = np.full(len(ids), -1)
            spot[some] = np.arange(len(some))
            e = panel[a] == q
            shift, off, most = lay(spot[near[panel[near] == q]], spot[a[e]], spot[b[e]], ends[e], long[e], step[e], area[ids[some]], relief, rng)
            plain[some] = True if off is None else off
            uv[mine[np.isin(own, some)]] += shift
            said.append(f'{area[ids[some]].sum() * 1e4:.0f} cm2 ' + ('without folds' if off is None else
                        f'{area[ids[some[~off]]].sum() / area[ids[some]].sum():.0%} with folds, line {most[0]:.0f} and at most {most[1]:.0f} degrees'))
        uv[mine[plain[own]], 0] -= whole * np.ceil((uv[mine, 0].max() + .1) / whole)
        both, less = np.zeros(len(ids), bool), np.zeros(len(ids), bool)
        np.logical_or.at(both, own, uv[mine, 0] > 0.)
        np.logical_or.at(less, own, uv[mine, 0] < 0.)
        if (both & less).any():
            raise ValueError(f'{names[k]}: {(both & less).sum()} faces have both signs of U, their weave would be squeezed')
        print(f'HUSH {names[k]}: folds stay on {area[ids[~plain]].sum() / area[ids].sum():.0%} of the cloth. Panels: '
              + '; '.join(said) + '. Faces with both signs of U: 0', flush=True)
    layer.foreach_set('vector', uv.astype('f').ravel())
    mesh['hushed'] = 1
