"""Calmer dyes and wear for the new garments and props, as "finish" in surface.json says.

Run alone it cures two marks of the first sculpt, between setin_cure.py and setin_dye.py: a dent in the skin of the
neck, and pale kerchief paint on the hair along the front edge of the kerchief.
    python -B cast/21/surface.py Saved/ShuangjinR2/surface/cured
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from setin_dye import dress  # noqa: E402,F401  called by surface.apply

DENT, REACH = (-.0412, .0052, 1.4242), .0100     # bind pose, metres
FRONT = ((-.075, .075), (-.09, -.015), (1.615, 1.680))       # where the kerchief meets the hair


def smooth_neck(folder):
    import numpy as np
    from PIL import Image
    import core
    from setin_dye import ease, labels, put
    p = core.person(21)
    path = folder / p.key / core.map_path(p, 'N').name
    image = Image.open(path)
    whole = np.asarray(image.convert('RGB'))
    info = labels(21, image.width)
    texel, names = info['texel'], [str(n) for n in info['names']]
    far = np.linalg.norm(info['P'] - np.array(DENT), axis=1)
    at = (far < REACH) & (info['label'] == names.index('head')) & (info['N'][:, 0] < -.3)
    values = whole.reshape(-1, 3)[texel].copy()
    share = ease(REACH, .75 * REACH, far[at])[:, None]
    v = values[at] / 127.5 - 1.
    v += (np.array([0., 0., 1.]) - v) * share
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    values[at] = np.rint((v + 1.) * 127.5).astype('u1')
    put(image, whole, values, at, texel, image.width, path)
    print(f'21 neck smoothed on {at.sum()} texels')


def hair_to_the_edge(folder):
    """What is hair by its label and pale by its paint takes the paint of the nearest dark hair."""
    import numpy as np
    from PIL import Image
    from scipy.spatial import cKDTree
    import core
    from setin_dye import labels, put
    p = core.person(21)
    info = labels(21, 4096)
    texel, P, names = info['texel'], info['P'], [str(n) for n in info['names']]
    here = (info['label'] == names.index('hair')) & np.all([(P[:, k] > a) & (P[:, k] < b) for k, (a, b) in enumerate(FRONT)], 0)
    for tag in ('D', 'ORM'):
        path = folder / p.key / core.map_path(p, tag).name
        image = Image.open(path)
        whole = np.asarray(image.convert('RGB'))
        values = whole.reshape(-1, 3)[texel].copy()
        if tag == 'D':
            tint = values.max(1).astype('i') - values.min(1)
            pale = here & ((values.max(1) > 44) | (tint > 8))
            dark = np.flatnonzero(here & (values.max(1) < 40) & (tint < 6))
            pick = dark[cKDTree(P[dark]).query(P[pale] + [0., 0., -.004], workers=2)[1]]
        values[pale] = values[pick]
        put(image, whole, values, pale, texel, image.width, path)
    print(f'21 hair painted to the kerchief on {pale.sum()} texels')


if __name__ == '__main__':
    smooth_neck(Path(sys.argv[1]))
    hair_to_the_edge(Path(sys.argv[1]))
