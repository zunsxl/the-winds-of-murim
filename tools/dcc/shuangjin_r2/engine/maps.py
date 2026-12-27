"""Textures and measured values the lab needs beside the delivered maps. Python 3.12, no Unreal.

    python -B maps.py --ids 10 19 24

Writes Saved/ShuangjinR2/engine/maps: pores, the stage's plaster and stone, and flat
stand-ins for maps that do not exist yet. Each person gets people/<NN>.json with the
colour of their own warm skin, measured in linear light on the pinned face chart, so
the scattering follows the approved face. Seeds are fixed.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import core  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import guest  # noqa: E402

DEST = core.WORK / 'engine' / 'maps'
N = 1024
TILES = ('Pore', 'Plaster', 'Stone')
FLAT = {   # One colour each, used until the real map arrives.
    'White_D': (255, 255, 255), 'Flat_N': (128, 128, 255), 'Cloth_ORM': (255, 205, 0),
    'None_MSK': (0, 0, 0, 0), 'Hemp_CLS': (255, 0, 0, 0), 'Mid_HRT': (128, 128, 255),
}


def linear(srgb):
    return np.where(srgb > .04045, ((srgb + .055) / 1.055) ** 2.4, srgb / 12.92)


def noise(rng, sigma):
    a = nd.gaussian_filter(rng.standard_normal((N, N)), sigma, mode='wrap')
    return a / a.std()


def normal_map(height, strength):
    """OpenGL +Y tangent normals of a tiling height field."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * .5 * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * .5 * strength
    n = np.dstack((-dx, dy, np.ones_like(dx)))   # Rows run down the image, +Y runs up.
    return np.uint8(np.round((n / np.linalg.norm(n, axis=2, keepdims=True) * .5 + .5) * 255))


def paint(name):
    """A height tile. ORM holds R cavity, G roughness and B a per-stone value or stain."""
    rng = np.random.default_rng(sum(map(ord, name)))
    value = np.full((N, N), .5)
    if name == 'Pore':      # 16 mm: uneven pits joined by faint creases.
        pits = np.zeros((N, N))
        at = (rng.random((5200, 2)) * N).astype(int)
        pits[tuple(at.T)] = rng.uniform(.4, 1., len(at))
        small, big = (nd.gaussian_filter(pits, s, mode='wrap') for s in (2.2, 4.))
        h = -(small / small.max() * 1.2 + big / big.max()) + np.abs(noise(rng, 7)) ** .5 * .28
        strength, rough = 4.5, .5 + noise(rng, 14) * .05
    elif name == 'Plaster':     # 160 cm: trowel waves, sand and rain stains.
        h = noise(rng, 60) * 1.4 + noise(rng, 14) * .35 + noise(rng, 1.3) * .10
        value = .5 + .12 * noise(rng, 90) + .05 * noise(rng, 9)
        strength, rough = .8, .86 + .03 * noise(rng, 5)
    else:       # Stone, 160 cm: three courses of dressed slabs with worn joints.
        y, x = np.mgrid[:N, :N] / N
        row = np.floor(y * 3).astype(int)
        across = x * 2 + row * .37
        slab = (np.floor(across).astype(int) % 2) + 2 * row
        wander = noise(rng, 30) * .006
        edge = np.minimum(np.minimum(across % 1, 1 - across % 1) / 2,
                          np.minimum(y * 3 % 1, 1 - y * 3 % 1) / 3) + wander
        top = np.clip(edge / .012, 0, 1) ** .6
        tilt = rng.uniform(-1, 1, 6)[slab] * (x % .5 - .25) * 9 + rng.uniform(-1, 1, 6)[slab] * (y % .33 - .16) * 9
        h = top * 7 + (noise(rng, 22) * .8 + noise(rng, 2) * .22 + tilt) * top
        value = rng.uniform(.3, .75, 6)[slab] + .06 * noise(rng, 12)
        strength, rough = .9, .72 + .05 * noise(rng, 8)
    low, high = np.quantile(h, (.02, .98))
    keep(Image.fromarray(normal_map(h, strength)), f'T_SJ2Lab_{name}_N.png')
    layers = np.dstack(((h - low) / (high - low), rough, value))
    keep(Image.fromarray(np.uint8(np.clip(layers, 0, 1) * 255)), f'T_SJ2Lab_{name}_ORM.png')
    return name


def keep(image, name):
    """Write a map only when it changed, so the lab does not import and compile it again."""
    data, path = BytesIO(), DEST / name
    image.save(data, 'PNG')
    if not path.is_file() or path.read_bytes() != data.getvalue():
        path.write_bytes(data.getvalue())


def measure(i):
    """The person's warm skin, from clean and lit parts of the approved face."""
    p, folder = guest.person(i), guest.textures(i, 'pinned')
    stem = f'T_SJ_{p.key}_Face' if p is not guest.HUA_YAN else f'T_{p.key}_Body'        # her face shares an atlas
    read = lambda tag: np.asarray(Image.open(folder / f'{stem}_{tag}.png').convert('RGBA').resize((1024, 1024), Image.BOX))[..., :3] / 255.
    d, msk = linear(read('D')), read('MSK')
    clear = nd.binary_erosion((msk[..., 0] > .9 * msk[..., 0].max()) & (msk[..., 1] < .05) & (msk[..., 2] < .05), iterations=3)
    lum = d @ (.2126, .7152, .0722)
    low, high = np.quantile(lum[clear], (.4, .9))
    warm = np.median(d[clear & (lum > low) & (lum < high)], axis=0)
    data = dict(id=i, key=p.key, skin=[round(float(v), 4) for v in warm], source=f'{stem}_D.png')
    path, words = DEST / 'people' / f'{i:02d}.json', json.dumps(data, indent=1) + '\n'
    if not path.is_file() or path.read_text(encoding='utf-8') != words:
        path.write_text(words, encoding='utf-8')
    return data


def work(job):
    return paint(job) if isinstance(job, str) else measure(job)


def main(ids):
    (DEST / 'people').mkdir(parents=True, exist_ok=True)
    for name, colour in FLAT.items():
        keep(Image.new('RGBA' if len(colour) == 4 else 'RGB', (8, 8), colour), f'T_SJ2Lab_{name}.png')
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(work, [*TILES, *ids]):
            print(line, flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='*', default=[10, 19, 24])
    main(ap.parse_args().ids)
