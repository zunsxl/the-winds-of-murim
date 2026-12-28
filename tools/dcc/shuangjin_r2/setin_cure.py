"""Set-in after a bake: skin colour on cloth and cloth colour on skin, repaired place by place.

    python -B setin_cure.py 1 --base FOLDER [--out FOLDER]

Run it first, on the baked maps, then setin_dye.py. "cures" in cast/<NN>/surface.json lists the places,
metres in the bind pose:
    {"cloth": "shoes", "at": [x, y, z], "r": 0.03}          all skin in the ball becomes that garment
    {"cloth": "jacket", "over": ["buttons"], ...}           the named garments in the ball become it
    {"skin": 1, "at": [x, y, z], "r": 0.02}                 all cloth in the ball becomes skin
    {"shade": 0.5, "at": ..., "r": ..., "facing": ...}      cloth in the ball gets darker, for the inside of a cuff
    {"face": "scarf", "at": ..., "r": ..., "facing": ...}   the top of a garment that lies in the face map takes its dye
"at" may hold two points, which makes it a tube. "facing": [x, y, z] keeps to the side that looks that way.
"least" is the cosine it asks for, on normals smoothed over about 4 mm. "below" and "above" cut the ball at a
height. The labels of the bake say what is skin and what is cloth, because the skin mask is empty on some chests.

The new paint is the garment's own, from the nearest plain place beyond its stitched edge, or the mean of the skin beside.
Relief stays as it was. Nothing outside the places changes, and the tool proves it.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import core
import surface_palette as palette
from setin_dye import ease, labels, padded, palette_linear, palette_srgb


def inside(P, N, row):
    at = np.array(row['at'], 'd')
    q = P - at[:3]
    if len(at) == 6:
        u = at[3:] - at[:3]
        q = q - np.clip(q @ u / (u @ u), 0., 1.)[:, None] * u
    out = np.linalg.norm(q, axis=1) < row['r']
    out &= (P[:, 2] < row.get('below', 9.)) & (P[:, 2] > row.get('above', -9.))
    at = np.flatnonzero(out)
    if 'facing' in row and len(at):
        way = np.array(row['facing'], 'd')
        soft = N[cKDTree(P).query(P[at], k=60, workers=2)[1]].mean(1)
        soft /= np.maximum(np.linalg.norm(soft, axis=1, keepdims=True), 1e-9)
        out[at] = soft @ (way / np.linalg.norm(way)) > row.get('least', .2)
    return out


def touching(P, at, good):
    """Only patches that touch the paint they are to join. An island on open skin is no part of the edge."""
    if not len(at):
        return at
    pairs = cKDTree(P[at]).query_pairs(.0012, output_type='ndarray')
    group = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), (len(at),) * 2), False)[1]
    far = np.full(group.max() + 1, np.inf)
    np.minimum.at(far, group, cKDTree(P[good]).query(P[at], workers=2)[0])
    return at[(far[group] < .0015) & (np.bincount(group)[group] > 12)]


def cure(i, base, out):
    p, rows = core.person(i), core.settings(i, 'surface').get('cures', [])
    out.mkdir(parents=True, exist_ok=True)
    names = [f.name for f in sorted(base.glob('*.png'))]
    open_ = lambda tag: Image.open(base / core.map_path(p, tag).name)
    images = {t: open_(t) for t in ('D', 'ORM', 'MSK', 'CLS')}
    size, small = images['D'].width, images['MSK'].width
    info = labels(i, size)
    P, N, texel, title = info['P'].astype('d'), info['N'], info['texel'], [str(n) for n in info['names']]
    row_, col = np.divmod(texel, size)
    low = row_ * small // size * small + col * small // size          # the same place in the smaller masks
    flat = {t: np.asarray(im).reshape(-1, len(im.getbands())).copy() for t, im in images.items()}
    big = {t: flat[t][texel] for t in ('D', 'ORM')}
    mask = np.asarray(images['MSK'].convert('RGB')).reshape(-1, 3)[low]
    label = info['label'].astype('i').copy()
    skin, hair = [title.index(n) for n in ('head', 'skin') if n in title], title.index('hair') if 'hair' in title else -1
    moved, new, soft = np.zeros(len(texel), bool), np.zeros(len(texel), bool), {t: flat[t][low].copy() for t in ('MSK', 'CLS')}
    for row in [r for r in rows if 'face' not in r]:
        place = inside(P, N, row)
        bare = np.isin(label, skin)
        if 'shade' in row:
            at = np.flatnonzero(place & ~bare & (label != hair))
            depth = ease(row['r'], .7 * row['r'], np.linalg.norm(P[at] - np.array(row['at'][:3]), axis=1))[:, None]
            big['D'][at] = np.rint(palette_srgb(palette_linear(big['D'][at]) * (1. - (1. - row['shade']) * depth)) * 255.)
            moved[at] = True
            print(f"  {i:02d} shade at {row['at']}: {len(at)} texels", flush=True)
            continue
        if 'cloth' in row:
            named = [title.index(n) for n in row.get('over', ())]
            other = np.isin(label, named) if named else bare & (mask[:, 2] < 60)
            wrong, good = place & other, label == title.index(row['cloth'])
        else:
            wrong, good = place & ~bare & (label != hair), bare & (mask[:, 2] < 8)
        at, good = touching(P, np.flatnonzero(wrong), good & ~wrong), np.flatnonzero(good & ~wrong)
        good = good[np.linalg.norm(P[good] - P[at].mean(0), axis=1) < .12] if len(at) else good
        if not len(at) or len(good) < 50:
            print(f'  {i:02d} {row} found {len(at)} texels and {len(good)} to copy from: skipped')
            continue
        d = cKDTree(P[good]).query(P[at], workers=2)[0]
        if 'cloth' in row:
            # A piece of plain cloth is moved here whole, from beyond the stitched edge of the same garment.
            edge = cKDTree(P[label != title.index(row['cloth'])])
            for clear in (.011, .008, .004, 0.):
                plain = good[edge.query(P[good], distance_upper_bound=.02, workers=2)[0] > clear]
                if len(plain) > max(4 * len(at), 400):
                    break
            middle = plain[np.linalg.norm(P[plain] - P[at].mean(0), axis=1).argmin()]
            shift = P[plain[cKDTree(P[plain]).query(P[middle], k=min(len(plain), 2 * len(at)))[1]]].mean(0) - P[at].mean(0)
            pick = plain[cKDTree(P[plain]).query(P[at] + shift, workers=2)[1]]
            k = None
        else:
            sure = good[cKDTree(P[~bare]).query(P[good], distance_upper_bound=.01, workers=2)[0] > .0015]
            k = sure[cKDTree(P[sure]).query(P[at], k=24, workers=2)[1]]
            pick = k[:, 0]
        for t in big:
            old = big[t][at].copy()
            big[t][at] = big[t][pick] if k is None else big[t][k].astype('f').mean(1).round().astype('u1')
            if t == 'ORM':      # keep the real hollows
                big[t][at, 0] = np.minimum(big[t][at, 0], np.maximum(old[:, 0], 70))
        soft['MSK'][at], soft['CLS'][at] = soft['MSK'][pick], soft['CLS'][pick]
        label[at] = label[pick]                  # a later place sees what this one did
        moved[at] = new[at] = True
        print(f"  {i:02d} {row.get('cloth', 'skin')} at {row['at']}: {len(at)} texels, farthest {1000 * d.max():.1f} mm from good paint", flush=True)
    for t in ('D', 'ORM'):
        save(images[t], big[t], moved, texel, size, out / core.map_path(p, t).name)
    # The masks are half as large: a texel changes with the majority of its four.
    many, hit = np.bincount(low, minlength=small * small), np.bincount(low[new], minlength=small * small)
    change = np.flatnonzero((hit > 0) & (hit * 2 >= many))
    first = np.zeros(small * small, 'q')
    first[low[new]] = np.flatnonzero(new)
    for t in ('MSK', 'CLS'):
        a = flat[t].copy()
        a[change] = soft[t][first[change]]
        Image.fromarray(a.reshape(small, small, -1).squeeze(), images[t].mode).save(out / core.map_path(p, t).name, compress_level=3)
    done = [on_face(i, p, base, out, [r for r in rows if 'face' in r])] if any('face' in r for r in rows) else []
    for name in names:
        if name in done:
            continue
        if not (out / name).is_file() or name not in {core.map_path(p, t).name for t in images}:
            (out / name).write_bytes((base / name).read_bytes())
    now = np.asarray(Image.open(out / core.map_path(p, 'D').name)).reshape(size * size, -1)[texel]
    assert np.array_equal(now[~moved], flat['D'][texel][~moved]), 'something outside the places changed'
    print(f'{i:02d} cured {moved.sum()} texels in {len(rows)} places', flush=True)


def on_face(i, p, base, out, rows):
    """Cloth in the face map: only its colour, and only inside the place, with a soft shore."""
    from surface_atlas import Atlas, Mesh
    path = core.map_path(p, 'D', True).name
    image = Image.open(base / path)
    a = np.asarray(image).copy()
    chart = Atlas(Mesh(i), a.shape[0], slot=1)
    P, conf = chart.P.astype('d'), core.settings(i, 'surface')
    colour = palette_linear(a[..., :3].reshape(-1, 3)[chart.texel])
    first = colour.copy()
    for row in rows:
        at = np.flatnonzero(inside(P, chart.N, row))
        g = conf['garments'][row['face']]
        # setin_dye.py leaves skin alone and does not know this place, so the row may name the later dye itself.
        dye = (palette.linear(row['dye']) if 'dye' in row else palette.lifted(palette.linear(g['dye']), g['material'], {**conf, **g})) * .72
        light = colour[at] @ np.array([.2126, .7152, .0722])
        tone = np.clip(light / max(np.median(light), 1e-3), .3, 1.6)[:, None]**.6
        w = ease(row['r'], .75 * row['r'], np.linalg.norm(P[at] - row['at'], axis=1))[:, None]
        colour[at] += (dye * tone - colour[at]) * w
        print(f"  {i:02d} {row['face']} in the face map at {row['at']}: {len(at)} texels", flush=True)
    moved = np.abs(colour - first).max(1) > 1e-6
    save(image, np.rint(palette_srgb(colour) * 255.).astype('u1'), moved, chart.texel, a.shape[0], out / path)
    return path


def save(image, values, moved, texel, size, path):
    full = np.stack([padded(values[:, k], texel, size) for k in range(values.shape[1])], -1)
    on = padded(moved, texel, size)
    keep = np.asarray(image).reshape(size, size, -1).copy()
    keep[on, :full.shape[2]] = full[on]
    Image.fromarray(keep.squeeze(), image.mode).save(path, compress_level=3)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('ids', type=int, nargs='+')
    ap.add_argument('--base', type=Path, default=core.MAPS)
    ap.add_argument('--out', type=Path, default=core.WORK / 'surface' / 'cured')
    args = ap.parse_args()
    for i in args.ids:
        key = core.person(i).key
        cure(i, args.base / key, args.out / key)


if __name__ == '__main__':
    main()
