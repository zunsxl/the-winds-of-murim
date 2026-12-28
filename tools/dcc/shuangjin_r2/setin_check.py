"""What a set-in changed: which maps, which garments, and whether skin, hair or metal was touched.

    python -B setin_check.py 22 --before FOLDER [--after FOLDER]

FOLDER holds one folder per person as Saved/ShuangjinR2/maps does. Look at every line that names head, hair or skin:
only the places of setin_cure.py may stand there. "hair lost" must be 0.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

import core
from setin_dye import labels


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('ids', type=int, nargs='+')
    ap.add_argument('--before', type=Path, required=True)
    ap.add_argument('--after', type=Path, default=core.MAPS)
    args = ap.parse_args()
    for i in args.ids:
        p = core.person(i)
        a, b = args.before / p.key, args.after / p.key
        same = [f.stem for f in sorted(b.glob('*.png')) if f.read_bytes() == (a / f.name).read_bytes()]
        print(f'{i:02d} the same byte for byte: {", ".join(same) or "no map"}')
        read = lambda folder, tag: np.asarray(Image.open(folder / core.map_path(p, tag).name).convert('RGB'))
        old, new = read(a, 'D'), read(b, 'D')
        size = old.shape[0]
        info = labels(i, size)
        texel, P, names = info['texel'], info['P'], [str(n) for n in info['names']]
        wide = lambda m: np.asarray(Image.fromarray(m).resize((size, size), Image.NEAREST)).reshape(-1, 3)[texel]
        first, last = wide(read(a, 'MSK')), wide(read(b, 'MSK'))
        moved = (old != new).any(2).ravel()[texel]
        lost = (first[:, 2] > 90) & (last[:, 2].astype('i') < first[:, 2].astype('i') - 60)
        metal = read(a, 'ORM').reshape(-1, 3)[texel, 2] >= 90
        for what, on in (('hair lost', lost), ('metal', moved & metal), ('skin mask', moved & (first[:, 0] >= 128)),
                         *((name, moved & (info['label'] == n)) for n, name in enumerate(names))):
            if on.any() or what == 'hair lost':
                where = '' if not on.any() else ', bind ' + ' '.join(f'{lo:.3f}..{hi:.3f}' for lo, hi in zip(P[on].min(0), P[on].max(0)))
                print(f'   {what}: {on.sum()} texels{where}')


if __name__ == '__main__':
    main()
