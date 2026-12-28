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
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.spatial import cKDTree

import core
import surface_palette as palette
from setin_cure import inside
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


def repaint(i, folder, rows):
    """"line" and "become": colour, gloss, relief and masks of a place at once. Runs last, on the finished maps."""
    p = core.person(i)
    images = {t: Image.open(folder / core.map_path(p, t).name) for t in ('D', 'N', 'ORM', 'MSK', 'CLS')}
    size, small = images['D'].width, images['MSK'].width
    info = labels(i, size)
    P, N, texel, names = info['P'].astype('d'), info['N'], info['texel'], [str(n) for n in info['names']]
    row_, col = np.divmod(texel, size)
    low = row_ * small // size * small + col * small // size
    whole = {t: np.asarray(im.convert('RGB')).reshape(-1, 3) for t, im in images.items()}
    has = {t: whole[t][texel if whole[t].shape[0] == size**2 else low].astype('f8') for t in whole}
    label = info['label']
    for row in rows:
        D, M = has['D'], has['MSK']
        rosy = (D[:, 0] > 1.32 * D[:, 2]) & (D[:, 0] > 60.) & (M[:, 2] < 200.)
        fade = None
        if 'line' in row:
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
            place = far < row['r']
            soft = ease(row['r'], .7 * row['r'], far)
            jobs = [(np.flatnonzero(place & cloth), row['cloth']), (np.flatnonzero(place & ~cloth), 'skin')]
        else:
            place = inside(P, N, row)
            if 'only' in row:
                place &= np.isin(label, [names.index(n) for n in row['only']])
            if len(row['at']) == 6 and (row.get('flat') or row.get('outward')):
                a, b = np.array(row['at'][:3], 'd'), np.array(row['at'][3:], 'd')
                along = (P - a) @ (b - a) / ((b - a) @ (b - a))
                if row.get('flat'):                     # a tube with plain ends
                    place &= (along > 0.) & (along < 1.)
                if row.get('outward'):                  # the arm, not the inside of the cuff round it
                    out_ = P - a - along[:, None] * (b - a)
                    place &= (N * out_).sum(1) > .2 * np.linalg.norm(out_, axis=1)
            if row.get('hair'):                         # only what is painted as hair
                place &= (M[:, 2] > row.get('from', 90.)) & ~((D[:, 0] > 1.32 * D[:, 2]) & (D[:, 0] > 75.))
            soft = np.ones(len(P))
            if 'fade' in row:
                top, low_ = row['fade']
                strand = np.zeros(len(P))
                strand[place] = .30 * noise(P[place] * [1., 1., .10], .0014, 7) + .12 * noise(P[place] * [1., 1., .3], .005, 8)
                fade = np.clip((top - P[:, 2]) / (top - low_) + strand, 0., 1.)
                fade = fade * fade * (3. - 2. * fade)
            if 'rim' in row and place.any():            # the drawn seam and shade beside the old border go with it
                kin = ['skin', 'head'] if row['become'] == 'skin' else [row['become']]
                near = np.flatnonzero(np.isin(label, [names.index(n) for n in kin if n in names]) & ~place)
                near = near[np.linalg.norm(P[near] - P[place].mean(0), axis=1) < np.linalg.norm(P[place] - P[place].mean(0), axis=1).max() + .03]
                d = cKDTree(P[place]).query(P[near], distance_upper_bound=row['rim'])[0]
                beside = near[np.isfinite(d)]
                place[beside] = True
                soft[beside] = ease(row['rim'], .4 * row['rim'], d[np.isfinite(d)])
            jobs = [(np.flatnonzero(place), row['become'])]
        fresh = {t: v.copy() for t, v in has.items()}
        for at, what in jobs:
            if not len(at):
                print(f'  {i:02d} {what}: nothing there')
                continue
            if what == 'skin':
                clean = ~place & (rosy | (row.get('nape', 0) > 0) & (D[:, 0] > 1.32 * D[:, 2]) & (D[:, 0] > 60.))
                if row.get('sure'):                     # tone only from what the mask knows as skin
                    clean &= M[:, 0] > 200.
            else:
                clean = ~place & (label == names.index(what)) & (M[:, 0] < 30.) & (M[:, 2] < 30.) & ~rosy
            near = np.flatnonzero(clean)
            near = near[cKDTree(P[at][::20]).query(P[near], distance_upper_bound=.03)[0] < .03]
            _, of = np.unique(np.floor(P[near] / .003).astype('q'), axis=0, return_inverse=True)
            of, many = of.ravel(), np.bincount(of.ravel())
            mean = lambda v: np.stack([np.bincount(of, v[:, k]) for k in range(3)], 1) / many[:, None]
            Q = mean(P[near])
            keep = many > 3
            tone = {t: mean(has[t][near])[keep] for t in ('D', 'ORM')}
            put_ = {t: np.empty((len(at), 3)) for t in tone}
            for k in range(0, len(at), 6000):
                w = (((P[at[k:k + 6000], None] - Q[keep][None])**2).sum(-1) + .004**2)**-1.5
                w /= w.sum(1, keepdims=True)
                for t in tone:
                    put_[t][k:k + 6000] = w @ tone[t]
            if 'line' in row and what == 'skin':        # the cloth lies on the skin: a short soft shade
                shade = 1. - row.get('shade', .4) * np.exp(-(far[at] / .0028))
                put_['ORM'][:, 0] *= shade
                put_['D'] *= (1. - .22 * np.exp(-(far[at] / .0022)))[:, None]
            flat_ = has['N'][at] * .12 + np.array([128., 128., 255.]) * .88
            if row.get('weave'):                        # cloth with its own weave from the plainest square of that garment
                three = {t: has[t] for t in ('D', 'N', 'ORM')}
                own = np.flatnonzero(clean)
                made = plain(P, three, texel, size, own, at, plainest(three, texel, size, own), True)
                put_, flat_ = {'D': made['D'], 'ORM': made['ORM']}, made['N']
            a = soft[at, None] * (fade[at, None] if fade is not None else 1.)
            for t, v in (('D', put_['D']), ('ORM', put_['ORM']), ('N', flat_)):
                fresh[t][at] = has[t][at] + (v - has[t][at]) * a
            pick = near[cKDTree(P[near]).query(P[at])[1]]
            for t in ('MSK', 'CLS'):
                fresh[t][at] = has[t][at] + (has[t][pick] - has[t][at]) * (fade[at, None] if fade is not None else 1.)
            print(f"  {i:02d} {'line' if 'line' in row else 'become'} {what}: {len(at)} texels", flush=True)
        has = fresh
    for t in ('D', 'N', 'ORM'):
        new, old = np.rint(np.clip(has[t], 0, 255)).astype('u1'), whole[t][texel]
        if (new != old).any():
            put(images[t], whole[t].reshape(size, size, 3), new, (new != old).any(1), texel, size, folder / core.map_path(p, t).name)
    for t in ('MSK', 'CLS'):        # half as large: the mean of the four
        old = whole[t][low].astype('f8')
        n = np.maximum(np.bincount(low, minlength=small**2), 1)
        step = np.stack([np.bincount(low, has[t][:, k] - old[:, k], small**2) for k in range(3)], 1) / n[:, None]
        hit = np.abs(step).max(1) > .5
        a = np.asarray(images[t]).copy()
        bands = a.shape[2] if a.ndim == 3 else 1
        a = a.reshape(small**2, bands)
        c = min(bands, 3)
        a[hit, :c] = np.rint(np.clip(a[hit, :c] + step[hit, :c], 0, 255)).astype('u1')
        Image.fromarray(a.reshape(np.asarray(images[t]).shape), images[t].mode).save(folder / core.map_path(p, t).name, compress_level=3)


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


def touch(i, folder, last=False):
    p = core.person(i)
    rows = [r for r in core.settings(i, 'surface').get('touch', []) if not {'edge', 'line', 'become'} & set(r) and bool(r.get('last')) == last]
    if not rows:
        return
    info = labels(i, Image.open(folder / core.map_path(p, 'D').name).width)
    P, N, texel, names = info['P'].astype('d'), info['N'], info['texel'], [str(n) for n in info['names']]
    label, msk = info['label'], Image.open(folder / core.map_path(p, 'MSK').name).convert('RGB')
    images = {t: Image.open(folder / core.map_path(p, t).name) for t in ('D', 'N', *(['ORM'] if any('shade' in r or 'plain' in r for r in rows) else []))}
    size = images['D'].width
    red = np.asarray(msk.resize((size, size), Image.NEAREST)).reshape(-1, 3)[texel]
    whole = {t: np.asarray(im.convert('RGB')) for t, im in images.items()}
    flat = {t: a.reshape(-1, 3)[texel].copy() for t, a in whole.items()}
    moved = {t: np.zeros(len(texel), bool) for t in images}
    grains = {}
    for row in rows:
        what = next(k for k in ('even', 'blend', 'shade', 'plain', 'calm') if k in row)
        mine = np.isin(label, [names.index(n) for n in np.atleast_1d(row[what])])
        # Cures have changed owners since the bake. The mask knows: skin has red, hair has blue.
        bare = row[what] in ('head', 'skin')
        if row.get('new'):      # with what a cure has turned into this: its label still says the old thing, its mask no more
            if bare:
                mine |= red[:, 0] > 90
            else:
                mine |= np.isin(label, [names.index(n) for n in ('skin', 'head') if n in names]) & (red[:, 0] < 200)
        if not row.get('nape'):     # the hair mask fades out over the bare neck
            mine &= red[:, 2] < 60
        if not bare:
            mine &= red[:, 0] < (200 if row.get('new') else 128)
        elif not row.get('nape') and (red[mine, 0] > 128).mean() > .5:
            mine &= (red[:, 0] > 60) | bool(row.get('rim'))
        place, soft = mine.copy(), np.ones(len(P))
        if 'at' in row:
            place &= inside(P, N, row)
            a = np.array(row['at'], 'd')
            q = P - a[:3]
            if len(a) == 6:
                u = a[3:] - a[:3]
                q = q - np.clip(q @ u / (u @ u), 0., 1.)[:, None] * u
            soft = ease(row['r'], .7 * row['r'], np.linalg.norm(q, axis=1))
        if 'near' in row:
            other, mm = row['near']
            d = cKDTree(P[label == names.index(other)]).query(P, distance_upper_bound=mm / 1000.)[0]
            soft = soft * ease(mm / 1000., .6 * mm / 1000., np.where(np.isfinite(d), d, 9.))
            place &= np.isfinite(d)
        at = np.flatnonzero(place)
        if not len(at):
            print(f'  {i:02d} {row}: nothing there')
            continue
        if what == 'calm':
            v = flat['N'][at] / 127.5 - 1.
            v[:, :2] *= (1. - (1. - row.get('keep', .2)) * soft[at])[:, None]
            v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6)
            flat['N'][at] = np.rint((v + 1.) * 127.5).astype('u1')
            moved['N'][at] = True
        elif what == 'plain':
            fields = np.zeros(len(P), bool)
            for other in rows:
                if other.get('plain') == row[what]:
                    fields |= inside(P, N, other)
            soft = ease(row['r'], .88 * row['r'], np.linalg.norm(q, axis=1))
            clean = np.flatnonzero(mine & ~fields)
            if row[what] not in grains:
                grains[row[what]] = plainest(flat, texel, size, clean)
            new = plain(P, flat, texel, size, clean, at, grains[row[what]], bool(row.get('quiet')))
            for t, v in new.items():
                flat[t][at] = np.rint(np.clip(flat[t][at] + (v - flat[t][at]) * soft[at, None], 0., 255.)).astype('u1')
                moved[t][at] = True
        elif what == 'shade':
            middle = P[at].mean(0)
            reach = np.linalg.norm(P[at] - middle, axis=1).max()
            round_ = np.flatnonzero(mine & (np.linalg.norm(P - middle, axis=1) < reach + .04))
            here = flat['ORM'][at, 0].astype('f8')
            aim = slow(P[round_], np.repeat(flat['ORM'][round_, :1] / 255., 3, 1), row.get('mm', 6.), P[at])[:, 0] * 255.
            flat['ORM'][at, 0] = np.rint(np.clip(here + (aim - here) * soft[at], 0., 255.)).astype('u1')
            moved['ORM'][at] = True
        else:
            middle = P[at].mean(0)
            reach = np.linalg.norm(P[at] - middle, axis=1).max()
            round_ = np.flatnonzero(mine & (np.linalg.norm(P - middle, axis=1) < reach + .04))
            c = palette_linear(flat['D'][round_])
            here = palette_linear(flat['D'][at])
            fine = here / np.maximum(slow(P[round_], c, row.get('grain', 1.2), P[at]), 1e-4)
            if what == 'even':
                outside = np.setdiff1d(round_, at)
                pool = palette_linear(flat['D'][outside if len(outside) > 400 else round_])
                if row.get('beside'):       # the tone right beside the place, not that of the whole surrounding
                    clean = np.flatnonzero(mine & ~place)
                    clean = clean[np.linalg.norm(P[clean] - middle, axis=1) < reach + .03]
                    _, k = cKDTree(P[clean]).query(P[at], k=60, workers=2)
                    pool = palette_linear(flat['D'][clean])
                    aim = slow(P[at], np.median(pool[k], 1), 8., P[at])
                else:
                    aim = np.broadcast_to(np.median(pool, 0) if 'tone' not in row else palette_linear(np.array(row['tone'])), here.shape)
            else:
                aim = slow(P[round_], c, row.get('mm', 12.), P[at])
            new = aim * np.clip(fine, .75, 1.3)
            flat['D'][at] = np.rint(palette_srgb(here + (new - here) * soft[at, None]) * 255.).astype('u1')
            moved['D'][at] = True
        print(f"  {i:02d} {what} {row[what]}: {len(at)} texels", flush=True)
    for t, im in images.items():
        if moved[t].any():
            put(im, whole[t], flat[t], moved[t], texel, size, folder / core.map_path(p, t).name)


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
