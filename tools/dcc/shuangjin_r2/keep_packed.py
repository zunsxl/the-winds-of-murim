"""Keep the delivered paint after a fresh bake, except in named places.

    python -B tools/dcc/shuangjin_r2/keep_packed.py 6                    after the bake and every setin step
    python -B tools/dcc/shuangjin_r2/keep_packed.py 9 --copy             start from the delivered maps, no bake

A bake starts from the pinned maps and paints a whole person again. On some residents that also moves paint that was
reviewed: collars, a sash, a headband. PLACES names the only parts of the body maps where their new bake counts. All other
texels go back to Staging/Characters/ShuangjinR2/Textures. The face maps stay as they were baked. Whoever is not in
PLACES keeps the whole bake. Run it last, on the finished maps. For 20 then run setin_touch.py 20 --edges --maps
Saved/ShuangjinR2/maps once more, because his new shoulder is painted on the delivered maps.
"""
import argparse
import shutil
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

import core
from setin_dye import labels

Image.MAX_IMAGE_PIXELS = None
SIZE = 2048
PLACES = {                                  # resident: metres above the ground in the bind pose, and the surfaces
    6: (1.42, ('head', 'hair', 'skin')),
    9: (None, ()),                          # the bake changes the face alone
    18: (1.38, ('head', 'hair', 'skin')),
    20: (None, ()),                         # his shoulder is painted by setin_touch.py --edges
}


def chosen(i):
    """Which texels of the body maps keep the new bake, as a square mask. Gutters follow their nearest texel."""
    height, parts = PLACES[i]
    if height is None:
        return np.zeros((SIZE, SIZE), bool)
    info = labels(i, SIZE)
    names = [str(n) for n in info['names']]
    fresh = np.isin(info['label'], [names.index(n) for n in parts if n in names]) & (info['P'][:, 2] > height)
    mask = np.zeros(SIZE * SIZE, 'u1')
    mask[info['texel']] = 1 + fresh
    mask = mask.reshape(SIZE, SIZE)
    row, column = distance_transform_edt(mask == 0, return_distances=False, return_indices=True)
    return mask[row, column] == 2


def merged(packed, baked, fresh):
    """The packed picture with the baked one where fresh is set. fresh may have another size."""
    old, new = np.asarray(packed), np.asarray(baked)
    if old.shape != new.shape:
        raise ValueError(f'The delivered map is {old.shape} and the baked one {new.shape}')
    where = np.asarray(Image.fromarray(fresh).resize(packed.size, Image.NEAREST))
    out = old.copy()
    out[where] = new[where]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('id', type=int)
    ap.add_argument('--copy', action='store_true', help='Take every delivered map, face included')
    args = ap.parse_args()
    p = core.person(args.id)
    packed, baked = core.STAGE / 'Textures' / p.key, core.MAPS / p.key
    if args.copy:
        baked.mkdir(parents=True, exist_ok=True)
        for f in sorted(packed.glob('*.png')):
            shutil.copyfile(f, baked / f.name)
        print(f'{p.key}: every map is the delivered one')
        return
    if args.id not in PLACES:
        sys.exit(f'{args.id} has no entry in PLACES, so the whole bake stays')
    fresh = chosen(args.id)
    for f in sorted(packed.glob('*.png')):
        if '_Face_' in f.name:
            continue
        with Image.open(f) as old, Image.open(baked / f.name) as new:
            out = merged(old, new, fresh)
            changed = int((out != np.asarray(old)).reshape(*out.shape[:2], -1).any(-1).sum())
        if changed:
            Image.fromarray(out).save(baked / f.name)
        else:
            shutil.copyfile(f, baked / f.name)
        print(f'{f.name}: {changed} texels differ from the delivery')


if __name__ == '__main__':
    main()
