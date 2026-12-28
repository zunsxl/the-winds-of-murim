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
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import core
import surface_palette as palette
from setin_dye import ease, labels, padded, palette_linear, palette_srgb


@dataclass
class Texels:
    """The covered texels of a body map: where each lies in the bind pose, which way it looks and which garment it belongs to."""
    P: np.ndarray
    N: np.ndarray
    at: np.ndarray          # its number in the whole map
    label: np.ndarray       # its garment, a number in names
    names: list
    size: int

    def of(self, *names):
        """The texels of these garments. Not everybody has a head, skin or hair in this map. Any other unknown name is a slip and raises."""
        return np.isin(self.label, [self.names.index(n) for n in names if n in self.names or n not in ('head', 'skin', 'hair')])

    def lower(self, small):
        """The same places in a map of `small` texels a side."""
        row, col = np.divmod(self.at, self.size)
        return row * small // self.size * small + col * small // self.size


def texels(i, size):
    info = labels(i, size)
    return Texels(info['P'].astype('d'), info['N'], info['texel'], info['label'].astype('i'), [str(n) for n in info['names']], size)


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


def darken(i, b, paint, row):
    """"shade": the cloth in the place gets darker. Returns its texels."""
    at = np.flatnonzero(inside(b.P, b.N, row) & ~b.of('head', 'skin', 'hair'))
    depth = ease(row['r'], .7 * row['r'], np.linalg.norm(b.P[at] - np.array(row['at'][:3]), axis=1))[:, None]
    paint['D'][at] = np.rint(palette_srgb(palette_linear(paint['D'][at]) * (1. - (1. - row['shade']) * depth)) * 255.)
    print(f"  {i:02d} shade at {row['at']}: {len(at)} texels", flush=True)
    return at


def wrong_and_good(b, blue, row):
    """The texels in the place that have the wrong paint, and all that have the right one. blue: the hair mask."""
    place, bare = inside(b.P, b.N, row), b.of('head', 'skin')
    if 'cloth' not in row:
        return place & ~bare & ~b.of('hair'), bare & (blue < 8)
    other = b.of(*row['over']) if row.get('over') else bare & (blue < 60)
    return place & other, b.of(row['cloth'])


def from_cloth(b, at, good, name):
    """Where the paint of each texel comes from: a piece of plain cloth is moved here whole, from beyond the stitched edge of the same garment."""
    P = b.P
    edge = cKDTree(P[~b.of(name)])
    for clear in (.011, .008, .004, 0.):
        plain = good[edge.query(P[good], distance_upper_bound=.02, workers=2)[0] > clear]
        if len(plain) > max(4 * len(at), 400):
            break
    middle = plain[np.linalg.norm(P[plain] - P[at].mean(0), axis=1).argmin()]
    shift = P[plain[cKDTree(P[plain]).query(P[middle], k=min(len(plain), 2 * len(at)))[1]]].mean(0) - P[at].mean(0)
    return plain[cKDTree(P[plain]).query(P[at] + shift, workers=2)[1]]


def from_skin(b, at, good):
    """The 24 nearest texels of skin for each, the nearest first, none of them right beside cloth."""
    sure = good[cKDTree(b.P[~b.of('head', 'skin')]).query(b.P[good], distance_upper_bound=.01, workers=2)[0] > .0015]
    return sure[cKDTree(b.P[sure]).query(b.P[at], k=24, workers=2)[1]]


def mend(i, b, paint, soft, blue, row):
    """"cloth" and "skin": new paint, masks and labels for one place. Returns its texels, none when it was skipped."""
    P = b.P
    wrong, good = wrong_and_good(b, blue, row)
    at, good = touching(P, np.flatnonzero(wrong), good & ~wrong), np.flatnonzero(good & ~wrong)
    good = good[np.linalg.norm(P[good] - P[at].mean(0), axis=1) < .12] if len(at) else good
    if not len(at) or len(good) < 50:
        print(f'  {i:02d} {row} found {len(at)} texels and {len(good)} to copy from: skipped')
        return at[:0]
    d = cKDTree(P[good]).query(P[at], workers=2)[0]
    many = None if 'cloth' in row else from_skin(b, at, good)
    pick = from_cloth(b, at, good, row['cloth']) if many is None else many[:, 0]
    hollow = np.maximum(paint['ORM'][at, 0], 70)
    for a in paint.values():
        a[at] = a[pick] if many is None else a[many].astype('f').mean(1).round().astype('u1')
    paint['ORM'][at, 0] = np.minimum(paint['ORM'][at, 0], hollow)       # keep the real hollows
    for a in soft.values():
        a[at] = a[pick]
    b.label[at] = b.label[pick]                 # a later place sees what this one did
    print(f"  {i:02d} {row.get('cloth', 'skin')} at {row['at']}: {len(at)} texels, farthest {1000 * d.max():.1f} mm from good paint", flush=True)
    return at


def thin_out(whole, soft, new, low, small):
    """The masks are half as large: a texel changes with the majority of its four."""
    many, hit = np.bincount(low, minlength=small * small), np.bincount(low[new], minlength=small * small)
    change = np.flatnonzero((hit > 0) & (hit * 2 >= many))
    first = np.zeros(small * small, 'q')
    first[low[new]] = np.flatnonzero(new)
    a = whole.copy()
    a[change] = soft[first[change]]
    return a.reshape(small, small, -1).squeeze()


def cure(i, base, out):
    p, rows = core.person(i), core.settings(i, 'surface').get('cures', [])
    out.mkdir(parents=True, exist_ok=True)
    names = [f.name for f in sorted(base.glob('*.png'))]
    file = {t: core.map_path(p, t).name for t in ('D', 'ORM', 'MSK', 'CLS')}
    images = {t: Image.open(base / name) for t, name in file.items()}
    size, small = images['D'].width, images['MSK'].width
    b = texels(i, size)
    low = b.lower(small)
    flat = {t: np.asarray(im).reshape(-1, len(im.getbands())).copy() for t, im in images.items()}
    paint, soft = {t: flat[t][b.at] for t in ('D', 'ORM')}, {t: flat[t][low] for t in ('MSK', 'CLS')}
    blue = np.asarray(images['MSK'].convert('RGB')).reshape(-1, 3)[low, 2]
    moved, new = np.zeros(len(b.at), bool), np.zeros(len(b.at), bool)
    for row in [r for r in rows if 'face' not in r]:
        if 'shade' in row:
            moved[darken(i, b, paint, row)] = True
        else:
            at = mend(i, b, paint, soft, blue, row)
            moved[at] = new[at] = True
    for t in paint:
        save(images[t], paint[t], moved, b.at, size, out / file[t])
    for t in soft:
        Image.fromarray(thin_out(flat[t], soft[t], new, low, small), images[t].mode).save(out / file[t], compress_level=3)
    face = [r for r in rows if 'face' in r]
    done = on_face(i, p, base, out, face) if face else None
    for name in names:
        if name != done and (name not in file.values() or not (out / name).is_file()):
            (out / name).write_bytes((base / name).read_bytes())
    now = np.asarray(Image.open(out / file['D'])).reshape(size * size, -1)[b.at]
    assert np.array_equal(now[~moved], flat['D'][b.at][~moved]), 'something outside the places changed'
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
