"""Light the tiles without a renderer: python -B tiles_sheet.py out.jpg Hemp Silk ...

Left: 20 mm of cloth at 25 texels a millimetre. Middle: 200 mm as one pixel
sees it at 2 m, with the lamp on the left. Right: the same with the lamp moved.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import core

DYES = {'Hemp': '54302A', 'Linen': '8E8470', 'Silk': '3F2630', 'Brocade': '3F2630', 'Quilt': '5A2A22',
        'Leather': '4A3526', 'Lacquer': '2A2324', 'Iron': '8C8A88', 'Bronze': 'A07C48', 'Timber': '6A4E34',
        'Rope': '8A7448', 'Ceramic': '7C9A8C', 'Fray': '54302A', 'Straw': '8A7448'}


def srgb(c):
    return np.where(c > .0031308, 1.055 * np.clip(c, 1e-6, None)**(1 / 2.4) - .055, 12.92 * c)


def linear(c):
    return np.where(c > .04045, ((c + .055) / 1.055)**2.4, c / 12.92)


def read(name, tag):
    return np.asarray(Image.open(core.MAPS / f'T_SJ2_{name}_{tag}.png'), 'f') / 255.


def shade(albedo, normal, rough, metal, azimuth):
    """One lamp at 35 degrees, a dim sky and a simple GGX lobe, seen from the front."""
    a, e = np.radians(azimuth), np.radians(35.)
    lamp = np.array([np.sin(a) * np.cos(e), np.sin(e) * .6, np.cos(a) * np.cos(e) * .7])
    lamp /= np.linalg.norm(lamp)
    half = lamp + (0., 0., 1.)
    half /= np.linalg.norm(half)
    nl, nh = np.clip(normal @ lamp, 0, 1), np.clip(normal @ half, 0, 1)
    nv = np.clip(normal[..., 2], .05, 1)
    r2 = np.clip(rough, .08, 1)**4
    spec = r2 / (np.pi * (nh**2 * (r2 - 1) + 1)**2) * .25 / np.maximum(nv * .9 + .1, .1)
    f0 = .04 * (1 - metal[..., None]) + albedo * metal[..., None]
    return 2.6 * nl[..., None] * (albedo * (1 - metal[..., None]) / np.pi * 1.4 + spec[..., None] * f0) \
        + .55 * albedo * (.5 + .5 * normal[..., 1:2]) * (1 - .5 * metal[..., None])


def dyed(name):
    width = json.loads((core.MAPS / 'tiles.json').read_text(encoding='utf-8'))[name]['width_m']
    dye = linear(np.array([int(DYES[name][k:k + 2], 16) for k in (0, 2, 4)]) / 255.)
    n = read(name, 'N') * 2 - 1
    if name in ('Fray', 'Straw'):
        da = read(name, 'DA')
        albedo = linear(da[..., :3]) * dye * da[..., 3:] + .35 * (1 - da[..., 3:])
        return width, albedo, n, np.full(da.shape[:2], .88), np.zeros(da.shape[:2])
    orm = read(name, 'ORM')
    return width, linear(read(name, 'D')) * dye, n, orm[..., 1], orm[..., 2]


def panel(name, size=620):
    width, albedo, n, rough, metal = dyed(name)
    px = albedo.shape[0] / (width * 1000.)
    cut = max(8, round(20 * px))
    crop = lambda a: a[:cut, :cut]
    near = shade(crop(albedo), crop(n), crop(rough), crop(metal), -60)
    out = [Image.fromarray((np.clip(srgb(near), 0, 1) * 255).astype('uint8')).resize((size, size), Image.LANCZOS)]
    # At 2 m the torso view shows about 0.68 mm per pixel. Light first, then filter.
    for azimuth in (-60, 60):
        lit = shade(albedo, n, rough, metal, azimuth)
        reps = int(np.ceil(size * .68 / (width * 1000.)))
        small = max(8, round(width * 1000. / .68))
        im = np.stack([np.asarray(Image.fromarray(lit[..., c].astype('f')).resize((small, small), Image.BOX))
                       for c in range(3)], -1)
        im = np.tile(im, (reps, reps, 1))[:size, :size]
        out.append(Image.fromarray((np.clip(srgb(im), 0, 1) * 255).astype('uint8')))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dest', type=Path)
    ap.add_argument('names', nargs='+')
    args = ap.parse_args()
    size, font = 620, ImageFont.load_default(20)
    out = Image.new('RGB', (size * 3 + 20, (size + 6) * len(args.names)), (20, 20, 20))
    draw = ImageDraw.Draw(out)
    for r, name in enumerate(args.names):
        for c, im in enumerate(panel(name, size)):
            out.paste(im, (c * (size + 10), r * (size + 6)))
        draw.text((10, r * (size + 6) + 8), name, font=font, fill=(255, 240, 200))
    args.dest.parent.mkdir(parents=True, exist_ok=True)
    out.save(args.dest, quality=93)


if __name__ == '__main__':
    main()
