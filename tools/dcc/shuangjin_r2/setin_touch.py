"""Set-in after a bake: fine repairs inside one garment or on skin. Runs between setin_cure.py and setin_dye.py, in place.

    python -B setin_touch.py 13 --maps FOLDER

"touch" in cast/<NN>/surface.json, places in metres in the bind pose, "at" one point, two points (a tube) or missing (everywhere):
    {"even": "collar", "at": ..., "r": .02}     smears go: the slow changes of tone take the tone round the place, the grain stays
    {"blend": "skin", "at": ..., "r": .05, "mm": 12}    a hard edge between two tones becomes a slow change over that many mm
    {"shade": "skin", "at": ..., "r": .02, "mm": 6}    the same for a hard edge in the painted occlusion (red of the ORM map)
    {"plain": "vest", "at": ..., "r": .1}       an old print goes for good: smooth tone from the clean cloth around, flat relief,
                                                and only the fine grain of the plainest square of the same garment
    {"calm": "scarf", "keep": .2}               relief of an old print goes: that share of the slope in the normal map stays
    {"edge": "collar", "at": ..., "r": ..., "mm": 4}    the border between this cloth and the skin becomes one calm line. These rows
                                                run after setin_dye.py, on its result: --edges
    {"line": [[[[x, y, z], ...], [1, 0, 0]], ...], "cloth": "collar", "r": .012}    the border of cloth and skin set anew along a
                                                line, cloth on the side the arrow points to, all maps alike. After setin_dye.py
    {"become": "skin", "at": ..., "r": ..., "only": ["hair"], "hair": 1, "fade": [top, bottom]}    old paint, of hair for one,
                                                turns into skin or into a garment, all maps alike. After setin_dye.py
    "flat": 1 with "become" and two points: a tube with plain ends. "outward": 1 only what looks away from its axis. "rim": metres
                                                beside the place that are painted anew with it. "weave": 1 cloth with its weave. "quiet": 1 with plain, only the weave of the square. "sure": 1 takes the tone only from marked skin
    "beside": 1 with even                       takes the tone of the nearest texels outside the place
"new": 1 takes in what setin_cure.py has made there: cloth out of skin, or skin out of cloth. "nape": 1 also takes bare neck
that the soft hair mask covers. "rim": 1 also takes the last texels of the skin,
where the coarser mask already reads as cloth. "last": 1 runs after setin_dye.py, with --edges,
so that such new cloth takes the dyed tone beside it.
"near": [garment, mm] keeps to what lies that close to another garment. "facing" and "least" as in setin_cure.py.
"""
import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.spatial import cKDTree

import core
import surface_palette as palette
from setin_cure import inside, texels
from setin_dye import ease, labels, noise, palette_linear, palette_srgb, put


def slow(P, c, mm, near):
    """Colours averaged over `mm` in space, at the points `near`. Works on a grid of small cells, so that it is quick."""
    cell = max(mm / 5000., .0006)
    _, of = np.unique(np.floor(P / cell).astype('q'), axis=0, return_inverse=True)
    of = of.ravel()
    many = np.bincount(of)
    mean = lambda v: np.stack([np.bincount(of, v[:, k]) for k in range(3)], 1) / many[:, None]
    Q, q = mean(P), mean(c)
    far, k = cKDTree(Q).query(near, k=min(90, len(Q)), distance_upper_bound=mm / 1000. * 1.6, workers=2)
    w = np.where(np.isfinite(far), np.exp(-(far / (mm / 2000.))**2), 0.)
    k = np.minimum(k, len(Q) - 1)
    w *= many[k]**.5
    return (q[k] * w[..., None]).sum(1) / np.maximum(w.sum(1), 1e-9)[:, None]


def plainest(flat, texel, size, clean, step=24):
    """The plainest square of a garment in its maps, and the same without its fine grain."""
    y, x = texel // size, texel % size
    sheet = {t: np.zeros((size, size, 3), 'f4') for t in flat}
    good = np.zeros((size, size), 'f4')
    good[y[clean], x[clean]] = 1.
    for t in flat:
        sheet[t][y, x] = flat[t]
    slope = ((sheet['N'][..., :2] / 127.5 - 1.)**2).sum(-1)
    tone = np.log(sheet['D'].mean(-1) + 1.)
    whole = lambda a: np.pad(a, ((1, 0), (1, 0))).cumsum(0, 'f8').cumsum(1, 'f8')
    sums = [whole(a) for a in (good, slope, tone, tone**2)]
    for side in (160, 112, 80, 56):     # small garments have no large clean square
        part = lambda s: (s[side::step, side::step] - s[:-side:step, side::step] - s[side::step, :-side:step] + s[:-side:step, :-side:step]) / side**2
        full, bend, one, two = (part(s) for s in sums)
        cost = np.where(full > .9999, bend * 4. + np.maximum(two - one**2, 0.), np.inf)
        a, b = np.unravel_index(np.argmin(cost), cost.shape)
        if np.isfinite(cost[a, b]):
            break
    assert np.isfinite(cost[a, b]), 'no clean square'
    print(f'     grain from the square at {b * step},{a * step}, slope {bend[a, b]**.5:.3f}')
    cut = {t: s[a * step:a * step + side, b * step:b * step + side] for t, s in sheet.items()}
    return cut, {t: gaussian_filter(c, (9, 9, 0), mode='reflect') for t, c in cut.items()}


def plain(P, flat, texel, size, clean, at, grain, quiet=False):
    """Plain cloth for the texels `at`: tone and gloss from the clean texels around them, grain from the plainest square."""
    y, x = texel // size, texel % size
    cut, low = grain
    side = len(cut['D'])
    u, v = x[at] % (2 * side), y[at] % (2 * side)
    turn = np.stack((np.where(u < side, 1., -1.), np.where(v < side, 1., -1.)), 1)
    u, v = np.where(u < side, u, 2 * side - 1 - u), np.where(v < side, v, 2 * side - 1 - v)

    near = clean[cKDTree(P[at][::50]).query(P[clean], distance_upper_bound=.05, workers=2)[0] < .05]
    light = flat['D'][near].mean(1)
    near = near[np.abs(np.log((light + 1.) / (np.median(light) + 1.))) < .2]
    _, of = np.unique(np.floor(P[near] / .005).astype('q'), axis=0, return_inverse=True)
    of, many = of.ravel(), np.bincount(of.ravel())
    mean = lambda c: np.stack([np.bincount(of, c[:, k].astype('d')) for k in range(3)], 1) / many[:, None]
    Q, keep = mean(P[near]), many > 6
    out = {t: np.empty((len(at), 3)) for t in ('D', 'ORM')}
    for k in range(0, len(at), 8000):
        d = ((P[at[k:k + 8000], None] - Q[keep][None])**2).sum(-1)
        w = (d + .008**2)**-1.5
        w /= w.sum(1, keepdims=True)
        for t in out:
            out[t][k:k + 8000] = w @ mean(flat[t][near])[keep]
    most = 1.06 if quiet else 1.25      # quiet: a square with a crease in it gives its weave, not the crease
    out['D'] *= np.clip(cut['D'] / np.maximum(low['D'], 1.), .94 if quiet else .8, most)[v, u]
    more = (cut['ORM'] - low['ORM'])[v, u]
    if quiet:
        more[:, 0] = 0.
    out['ORM'] += more
    way = ((cut['N'] - low['N']) / 127.5)[v, u][:, :2] * turn
    if quiet:
        way *= np.minimum(1., .16 / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-6))
    out['N'] = (np.concatenate((way, np.sqrt(np.maximum(1. - (way**2).sum(1, keepdims=True), .1))), 1) + 1.) * 127.5
    return out


def smooth(points, extra):
    """A calm curve through points in space, 1 mm steps, drawn on by `extra` metres at its end."""
    q = np.array(points, 'd')
    u = np.r_[0., np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    s = np.arange(0., u[-1], .001)
    q = np.stack([np.interp(s, u, q[:, k]) for k in range(3)], 1)
    q = gaussian_filter1d(q, 5., axis=0, mode='nearest')
    way = q[-1] - q[-8]
    return np.r_[q, q[-1] + np.arange(.001, extra, .001)[:, None] * way / np.linalg.norm(way)]


@dataclass
class Place:
    """One row of "line" or "become": the texels it takes, how much of the new paint each gets, and who paints which."""
    on: np.ndarray
    soft: np.ndarray        # 0 to 1, the shore of the place
    jobs: list              # (texels, garment or 'skin')
    fade: np.ndarray        # 0 to 1, old paint that runs out in strands. The masks follow this alone
    far: np.ndarray = None  # metres from the line


def warm(D, least=60.):
    """Paint that has the hue of skin."""
    return (D[:, 0] > 1.32 * D[:, 2]) & (D[:, 0] > least)


def along_line(b, row):
    """The place of a "line" row: both sides of the drawn border."""
    P = b.P
    far, cloth = np.full(len(P), np.inf), np.zeros(len(P), bool)
    for points, to, *ends in row['line']:       # a third value: the line ends with its last point
        curve = smooth(points, .0015 if ends else .008)
        near = np.flatnonzero(np.linalg.norm(P - curve.mean(0), axis=1) < .12)
        d, k = cKDTree(curve).query(P[near], distance_upper_bound=row['r'] * 1.6)
        near, d, k = near[np.isfinite(d)], d[np.isfinite(d)], k[np.isfinite(d)]
        inner = (k > 0) & ((k < len(curve) - 1) | (not ends)) | (d < .002)      # nothing before the first point
        near, d, k = near[inner], d[inner], k[inner]
        way = np.gradient(curve, axis=0)[k]
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        side = np.array(to, 'd') - (way @ np.array(to, 'd'))[:, None] * way
        cloth[near] |= ((P[near] - curve[k]) * side).sum(1) > 0.
        far[near] = np.minimum(far[near], d)
    on = far < row['r']
    jobs = [(np.flatnonzero(on & cloth), row['cloth']), (np.flatnonzero(on & ~cloth), 'skin')]
    return Place(on, ease(row['r'], .7 * row['r'], far), jobs, np.ones(len(P)), far)


def in_tube(b, row):
    """"flat" and "outward": the part of a tube between its two points, and what looks away from its axis."""
    on = np.ones(len(b.P), bool)
    if len(row['at']) != 6:
        return on
    first, last = np.array(row['at'][:3], 'd'), np.array(row['at'][3:], 'd')
    along = (b.P - first) @ (last - first) / ((last - first) @ (last - first))
    if row.get('flat'):                     # a tube with plain ends
        on &= (along > 0.) & (along < 1.)
    if row.get('outward'):                  # the arm, not the inside of the cuff round it
        away = b.P - first - along[:, None] * (last - first)
        on &= (b.N * away).sum(1) > .2 * np.linalg.norm(away, axis=1)
    return on


def faded(P, on, top, low):
    """1 below the height `low`, 0 above `top`, and strands of the old paint between them."""
    strand = np.zeros(len(P))
    strand[on] = .30 * noise(P[on] * [1., 1., .10], .0014, 7) + .12 * noise(P[on] * [1., 1., .3], .005, 8)
    fade = np.clip((top - P[:, 2]) / (top - low) + strand, 0., 1.)
    return fade * fade * (3. - 2. * fade)


def beside(b, on, kin, wide):
    """The texels of the garments `kin` within `wide` metres of a place, and how much of its paint they take."""
    P = b.P
    near = np.flatnonzero(b.of(*kin) & ~on)
    middle = P[on].mean(0)
    near = near[np.linalg.norm(P[near] - middle, axis=1) < np.linalg.norm(P[on] - middle, axis=1).max() + .03]
    d = cKDTree(P[on]).query(P[near], distance_upper_bound=wide)[0]
    return near[np.isfinite(d)], ease(wide, .4 * wide, d[np.isfinite(d)])


def in_place(b, D, M, row):
    """The place of a "become" row."""
    P, what = b.P, row['become']
    on = inside(P, b.N, row)
    if 'only' in row:
        on &= b.of(*row['only'])
    if row.get('flat') or row.get('outward'):
        on &= in_tube(b, row)
    if row.get('hair'):                         # only what is painted as hair
        on &= (M[:, 2] > row.get('from', 90.)) & ~warm(D, 75.)
    fade, soft = faded(P, on, *row['fade']) if 'fade' in row else np.ones(len(P)), np.ones(len(P))
    if 'rim' in row and on.any():               # the drawn seam and shade beside the old border go with it
        more, share = beside(b, on, ['skin', 'head'] if what == 'skin' else [what], row['rim'])
        on[more], soft[more] = True, share
    return Place(on, soft, [(np.flatnonzero(on), what)], fade)


def clean_paint(b, D, M, on, what, row):
    """Paint outside the place that is surely that of the skin, or of the garment `what`."""
    rosy = warm(D) & (M[:, 2] < 200.)
    if what != 'skin':
        return ~on & b.of(what) & (M[:, 0] < 30.) & (M[:, 2] < 30.) & ~rosy
    clean = ~on & (warm(D) if row.get('nape', 0) > 0 else rosy)
    return clean & (M[:, 0] > 200.) if row.get('sure') else clean       # sure: only from what the mask knows as skin


def mixed(P, has, near, at):
    """Colour and gloss for the texels `at`, mixed from the texels `near`, the closest counting most."""
    _, of = np.unique(np.floor(P[near] / .003).astype('q'), axis=0, return_inverse=True)
    of, many = of.ravel(), np.bincount(of.ravel())
    mean = lambda v: np.stack([np.bincount(of, v[:, k]) for k in range(3)], 1) / many[:, None]
    keep = many > 3
    Q, tone = mean(P[near])[keep], {t: mean(has[t][near])[keep] for t in ('D', 'ORM')}
    out = {t: np.empty((len(at), 3)) for t in tone}
    for k in range(0, len(at), 6000):
        w = (((P[at[k:k + 6000], None] - Q[None])**2).sum(-1) + .004**2)**-1.5
        w /= w.sum(1, keepdims=True)
        for t in tone:
            out[t][k:k + 6000] = w @ tone[t]
    return out


def paint_over(b, has, fresh, place, at, what, row):
    """New paint, relief and masks for one job of a place. Reads `has` and writes `fresh`."""
    P = b.P
    clean = clean_paint(b, has['D'], has['MSK'], place.on, what, row)
    near = np.flatnonzero(clean)
    near = near[cKDTree(P[at][::20]).query(P[near], distance_upper_bound=.03)[0] < .03]
    if row.get('weave'):                        # cloth with its own weave from the plainest square of that garment
        three, own = {t: has[t] for t in ('D', 'N', 'ORM')}, np.flatnonzero(clean)
        new = plain(P, three, b.at, b.size, own, at, plainest(three, b.at, b.size, own), True)
    else:
        new = mixed(P, has, near, at)
        new['N'] = has['N'][at] * .12 + np.array([128., 128., 255.]) * .88
        if 'line' in row and what == 'skin':    # the cloth lies on the skin: a short soft shade
            new['ORM'][:, 0] *= 1. - row.get('shade', .4) * np.exp(-(place.far[at] / .0028))
            new['D'] *= (1. - .22 * np.exp(-(place.far[at] / .0022)))[:, None]
    fade = place.fade[at, None]
    for t, v in new.items():
        fresh[t][at] = has[t][at] + (v - has[t][at]) * (place.soft[at, None] * fade)
    pick = near[cKDTree(P[near]).query(P[at])[1]]
    for t in ('MSK', 'CLS'):
        fresh[t][at] = has[t][at] + (has[t][pick] - has[t][at]) * fade


def put_small(image, change, low, path):
    """Write a map that is half as large: each texel moves by the mean change of its four."""
    a = np.asarray(image)
    shape, small = a.shape, image.width
    a = a.reshape(small**2, -1).copy()
    n = np.maximum(np.bincount(low, minlength=small**2), 1)
    step = np.stack([np.bincount(low, change[:, k], small**2) for k in range(3)], 1) / n[:, None]
    hit, c = np.abs(step).max(1) > .5, min(a.shape[1], 3)
    a[hit, :c] = np.rint(np.clip(a[hit, :c] + step[hit, :c], 0, 255)).astype('u1')
    Image.fromarray(a.reshape(shape), image.mode).save(path, compress_level=3)


def repaint(i, folder, rows):
    """"line" and "become": colour, gloss, relief and masks of a place at once. Runs last, on the finished maps."""
    p = core.person(i)
    images = {t: Image.open(folder / core.map_path(p, t).name) for t in ('D', 'N', 'ORM', 'MSK', 'CLS')}
    size = images['D'].width
    b = texels(i, size)
    low = b.lower(images['MSK'].width)
    whole = {t: np.asarray(im.convert('RGB')).reshape(-1, 3) for t, im in images.items()}
    has = {t: whole[t][b.at if whole[t].shape[0] == size**2 else low].astype('f8') for t in whole}
    for row in rows:
        place = along_line(b, row) if 'line' in row else in_place(b, has['D'], has['MSK'], row)
        fresh = {t: v.copy() for t, v in has.items()}
        for at, what in place.jobs:
            if not len(at):
                print(f'  {i:02d} {what}: nothing there')
                continue
            paint_over(b, has, fresh, place, at, what, row)
            print(f"  {i:02d} {'line' if 'line' in row else 'become'} {what}: {len(at)} texels", flush=True)
        has = fresh
    for t in ('D', 'N', 'ORM'):
        new, old = np.rint(np.clip(has[t], 0, 255)).astype('u1'), whole[t][b.at]
        if (new != old).any():
            put(images[t], whole[t].reshape(size, size, 3), new, (new != old).any(1), b.at, size, folder / core.map_path(p, t).name)
    for t in ('MSK', 'CLS'):
        put_small(images[t], has[t] - whole[t][low], low, folder / core.map_path(p, t).name)


def edges(i, folder):
    """Skin and cloth trade the teeth of their border, and the mixed paint on it goes. Each side copies its own from 2 mm deeper."""
    p = core.person(i)
    rows = [r for r in core.settings(i, 'surface').get('touch', []) if 'edge' in r]
    if not rows:
        return
    images = {t: Image.open(folder / core.map_path(p, t).name) for t in ('D', 'ORM')}
    size = images['D'].width
    info = labels(i, size)
    P, N, texel = info['P'].astype('d'), info['N'], info['texel']
    whole = {t: np.asarray(im.convert('RGB')) for t, im in images.items()}
    flat = {t: a.reshape(-1, 3)[texel].copy() for t, a in whole.items()}
    moved = np.zeros(len(texel), bool)
    for row in rows:
        at = np.flatnonzero(inside(P, N, {**row, 'r': row['r'] + .006}))
        c = palette.lab(palette_linear(flat['D'][at]))
        wide = np.hypot(c[:, 1], c[:, 2])
        skin = ((c[:, 1] > 6.) & (wide > np.clip(.40 * c[:, 0], 8., 17.))).astype('d')
        for _ in range(2):          # specks first, then the line
            share = slow(P[at], np.repeat(skin[:, None], 3, 1), row.get('mm', 4.), P[at])[:, 0]
            skin = (share > .5).astype('d')
        share = slow(P[at], np.repeat(skin[:, None], 3, 1), 2.4, P[at])[:, 0]
        thin = inside(P[at], N[at], row) & (share > .08) & (share < .92)
        for side, deep in ((skin > .5, share > .97), (skin < .5, share < .03)):
            to, of = np.flatnonzero(thin & side), np.flatnonzero(deep)
            if len(to) and len(of) > 50:
                far, k = cKDTree(P[at[of]]).query(P[at[to]], k=6, workers=2)
                for t in flat:
                    flat[t][at[to]] = np.rint(flat[t][at[of[k]]].astype('f').mean(1)).astype('u1')
                moved[at[to]] = True
        print(f"  {i:02d} edge {row['edge']}: {thin.sum()} texels", flush=True)
    for t, im in images.items():
        put(im, whole[t], flat[t], moved, texel, size, folder / core.map_path(p, t).name)


@dataclass
class Spot:
    """One row of the finer repairs: which texels it takes and how much of the repair each gets."""
    row: dict
    kind: str
    name: str
    mine: np.ndarray        # the whole garment
    on: np.ndarray          # the part of it in the place
    at: np.ndarray          # the same as numbers
    soft: np.ndarray        # 0 to 1, the shore of the place
    far: np.ndarray         # metres from the point or the axis, None without "at"

    def round(self, P):
        """The garment in and round the place, up to 4 cm beyond it."""
        middle = P[self.at].mean(0)
        reach = np.linalg.norm(P[self.at] - middle, axis=1).max()
        return np.flatnonzero(self.mine & (np.linalg.norm(P - middle, axis=1) < reach + .04))


def owned(b, red, row, name):
    """The texels of a garment, or of the skin. Cures have changed owners since the bake. The mask `red` knows: skin has red, hair has blue."""
    mine, bare = b.of(*np.atleast_1d(name)), name in ('head', 'skin')
    new, nape = row.get('new'), row.get('nape')
    if new:                 # with what a cure has turned into this: its label still says the old thing, its mask no more
        mine |= red[:, 0] > 90 if bare else b.of('skin', 'head') & (red[:, 0] < 200)
    if not nape:            # the hair mask fades out over the bare neck
        mine &= red[:, 2] < 60
    if not bare:
        mine &= red[:, 0] < (200 if new else 128)
    elif not nape and not row.get('rim') and (red[mine, 0] > 128).mean() > .5:
        mine &= red[:, 0] > 60
    return mine


def spot(b, red, row):
    """The place of one row."""
    kind = next(k for k in STEPS if k in row)
    mine = owned(b, red, row, row[kind])
    on, soft, far = mine.copy(), np.ones(len(b.P)), None
    if 'at' in row:
        on &= inside(b.P, b.N, row)
        a = np.array(row['at'], 'd')
        q = b.P - a[:3]
        if len(a) == 6:
            u = a[3:] - a[:3]
            q = q - np.clip(q @ u / (u @ u), 0., 1.)[:, None] * u
        far = np.linalg.norm(q, axis=1)
        soft = ease(row['r'], .7 * row['r'], far)
    if 'near' in row:
        other, mm = row['near']
        d = cKDTree(b.P[b.of(other)]).query(b.P, distance_upper_bound=mm / 1000.)[0]
        soft = soft * ease(mm / 1000., .6 * mm / 1000., np.where(np.isfinite(d), d, 9.))
        on &= np.isfinite(d)
    return Spot(row, kind, row[kind], mine, on, np.flatnonzero(on), soft, far)


def do_calm(b, flat, s, *_):
    """"calm": less slope in the normal map."""
    v = flat['N'][s.at] / 127.5 - 1.
    v[:, :2] *= (1. - (1. - s.row.get('keep', .2)) * s.soft[s.at])[:, None]
    v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6)
    return {'N': (v + 1.) * 127.5}


def do_plain(b, flat, s, rows, grains):
    """"plain": smooth cloth in place of an old print. grains: the plainest square of each garment, found once."""
    fields = np.zeros(len(b.P), bool)
    for other in rows:
        if other.get('plain') == s.name:
            fields |= inside(b.P, b.N, other)
    clean = np.flatnonzero(s.mine & ~fields)
    if s.name not in grains:
        grains[s.name] = plainest(flat, b.at, b.size, clean)
    new = plain(b.P, flat, b.at, b.size, clean, s.at, grains[s.name], bool(s.row.get('quiet')))
    soft = ease(s.row['r'], .88 * s.row['r'], s.far)[s.at, None]
    return {t: np.clip(flat[t][s.at] + (v - flat[t][s.at]) * soft, 0., 255.) for t, v in new.items()}


def do_shade(b, flat, s, *_):
    """"shade": a hard edge in the painted occlusion becomes a slow change."""
    round_, out = s.round(b.P), flat['ORM'][s.at].copy()
    here = out[:, 0].astype('f8')
    aim = slow(b.P[round_], np.repeat(flat['ORM'][round_, :1] / 255., 3, 1), s.row.get('mm', 6.), b.P[s.at])[:, 0] * 255.
    out[:, 0] = np.rint(np.clip(here + (aim - here) * s.soft[s.at], 0., 255.))
    return {'ORM': out}


def tone_round(b, flat, s, round_):
    """The one tone that "even" gives a place, or with "beside" one for each texel."""
    if s.row.get('beside'):         # the tone right beside the place, not that of the whole surrounding
        P, middle = b.P, b.P[s.at].mean(0)
        clean = np.flatnonzero(s.mine & ~s.on)
        clean = clean[np.linalg.norm(P[clean] - middle, axis=1) < np.linalg.norm(P[s.at] - middle, axis=1).max() + .03]
        _, k = cKDTree(P[clean]).query(P[s.at], k=60, workers=2)
        return slow(P[s.at], np.median(palette_linear(flat['D'][clean])[k], 1), 8., P[s.at])
    if 'tone' in s.row:
        return palette_linear(np.array(s.row['tone']))
    outside = np.setdiff1d(round_, s.at)
    return np.median(palette_linear(flat['D'][outside if len(outside) > 400 else round_]), 0)


def do_tone(b, flat, s, *_):
    """"even" and "blend": another slow tone under the same fine grain."""
    P, round_ = b.P, s.round(b.P)
    c, here = palette_linear(flat['D'][round_]), palette_linear(flat['D'][s.at])
    fine = here / np.maximum(slow(P[round_], c, s.row.get('grain', 1.2), P[s.at]), 1e-4)
    aim = tone_round(b, flat, s, round_) if s.kind == 'even' else slow(P[round_], c, s.row.get('mm', 12.), P[s.at])
    new = aim * np.clip(fine, .75, 1.3)
    return {'D': palette_srgb(here + (new - here) * s.soft[s.at, None]) * 255.}


# Each returns new values for the texels of a spot, by map.
STEPS = {'even': do_tone, 'blend': do_tone, 'shade': do_shade, 'plain': do_plain, 'calm': do_calm}


def touch(i, folder, last=False):
    p = core.person(i)
    rows = [r for r in core.settings(i, 'surface').get('touch', []) if not {'edge', 'line', 'become'} & set(r) and bool(r.get('last')) == last]
    if not rows:
        return
    tags = ('D', 'N', 'ORM') if any('shade' in r or 'plain' in r for r in rows) else ('D', 'N')
    images = {t: Image.open(folder / core.map_path(p, t).name) for t in tags}
    size = images['D'].width
    b = texels(i, size)
    red = Image.open(folder / core.map_path(p, 'MSK').name).convert('RGB').resize((size, size), Image.NEAREST)
    red = np.asarray(red).reshape(-1, 3)[b.at]
    whole = {t: np.asarray(im.convert('RGB')) for t, im in images.items()}
    flat = {t: a.reshape(-1, 3)[b.at].copy() for t, a in whole.items()}
    moved = {t: np.zeros(len(b.at), bool) for t in images}
    grains = {}
    for row in rows:
        s = spot(b, red, row)
        if not len(s.at):
            print(f'  {i:02d} {row}: nothing there')
            continue
        for t, v in STEPS[s.kind](b, flat, s, rows, grains).items():
            flat[t][s.at] = np.rint(v).astype('u1')
            moved[t][s.at] = True
        print(f"  {i:02d} {s.kind} {s.name}: {len(s.at)} texels", flush=True)
    for t, im in images.items():
        if moved[t].any():
            put(im, whole[t], flat[t], moved[t], b.at, size, folder / core.map_path(p, t).name)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('ids', type=int, nargs='+')
    ap.add_argument('--maps', type=Path, default=core.WORK / 'surface' / 'cured')
    ap.add_argument('--edges', action='store_true')
    args = ap.parse_args()
    for i in args.ids:
        folder = args.maps / core.person(i).key
        if args.edges:
            touch(i, folder, True)
            if any('edge' in r for r in core.settings(i, 'surface').get('touch', [])):
                edges(i, folder)
            late = [r for r in core.settings(i, 'surface').get('touch', []) if 'line' in r or 'become' in r]
            if late:
                repaint(i, folder, late)
        else:
            touch(i, folder)


if __name__ == '__main__':
    main()
