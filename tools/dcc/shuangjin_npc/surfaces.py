"""Generate tileable, original material sets with the system Python (NumPy + Pillow).

Values in the detail tiles modulate individual vertex dyes. ORM is packed as
occlusion/roughness/metallic. Normal maps use +Y tangent space for Blender/glTF.
"""
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[3]
TEXTURES = ROOT / 'Staging' / 'Characters' / 'Shuangjin' / 'Textures'


def noise(rng, x, y, nx, ny=None):
    ny = ny or nx
    table = rng.standard_normal((ny, nx))
    u, v = x * nx, y * ny
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    a, b = u - i, v - j
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    return ((1 - a) * (1 - b) * table[j % ny, i % nx] +
            a * (1 - b) * table[j % ny, (i + 1) % nx] +
            (1 - a) * b * table[(j + 1) % ny, i % nx] +
            a * b * table[(j + 1) % ny, (i + 1) % nx])


def to_rgb(a):
    return np.repeat(a[:, :, None], 3, axis=2) if a.ndim == 2 else a


def maps(folder, name, colour, height, roughness, metal=0., occlusion=1.):
    dx = np.roll(height, 1, axis=1) - np.roll(height, -1, axis=1)
    dy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    t = np.stack((dx, dy, np.ones_like(dx)), axis=2)
    normal = t * (.5 / np.linalg.norm(t, axis=2, keepdims=True)) + .5
    orm = np.stack(np.broadcast_arrays(occlusion, roughness, metal), axis=2)
    for suffix, data in (('D', to_rgb(colour)), ('N', normal), ('ORM', orm)):
        a = np.rint(np.clip(data, 0, 1) * 255).astype('uint8')
        Image.fromarray(a).save(folder / f'T_SJ_{name}_{suffix}.png')


def generate(folder=TEXTURES):
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(511740)
    y, x = np.mgrid[0:512, 0:512] / 512.
    speck = rng.standard_normal(x.shape)
    w = 2. * np.pi
    medium = noise(rng, x, y, 21)
    low = noise(rng, x, y, 7)
    dye = .019 * low + .011 * medium + .011 * noise(rng, x, y, 76)
    # The warp and weft lift over one another. Introduce hand-spun slubs,
    # resist-dye mottling and a small registration error between the two.
    u = x + .00083 * medium + .00057 * low
    v = y + .00063 * noise(rng, x, y, 32)
    warp = np.cos(w * 88 * u)
    weft = np.cos(w * 80 * v)
    pick = .5 + .5 * np.sin(w * (44 * u + 40 * v))
    thread = warp * pick + weft * (1 - pick)
    slub = noise(rng, x, y, 120, 5) * .57 + noise(rng, x, y, 8, 100) * .43
    cloth = .888 + dye + .042 * thread + .025 * slub + .026 * speck
    height = .136 * thread + .08 * slub + .03 * speck + .09 * medium
    maps(folder, 'Ramie', cloth, height, .786 + dye - .069 * thread + .022 * speck,
         occlusion=.953 + .044 * thread)
    # Alternating broken-lozenge brocade in the warp. The pattern is mostly
    # a change of thread direction and sheen, visible at grazing angles.
    lozenge = np.maximum(np.abs(np.sin(w * (u + v) * 3)), np.abs(np.sin(w * (u - v) * 3)))
    pattern = np.exp(-((lozenge - .83) / .067) ** 2) + .65 * np.exp(-(lozenge / .25) ** 2)
    maps(folder, 'Damask', .914 + .52 * dye + .013 * speck + .039 * pattern + .022 * thread,
         .058 * thread + .082 * pattern + .018 * speck, .534 + .031 * thread - .12 * pattern + dye)
    grit = noise(rng, x, y, 144)
    stain = .05 * np.minimum(low + medium + 1., 0.)
    fleck = (.8 * speck + grit)
    grain = noise(rng, x + .008 * low, y, 155, 8)
    maps(folder, 'Timber', .883 + .044 * grain + .027 * fleck + dye + stain, .067 * grain +
         .034 * fleck + .074 * medium, .631 + .059 * grain - stain)
    scratches = np.minimum(noise(rng, x + .11 * y, y, 16, 218) + 1.54, 0.)
    maps(folder, 'Bronze', .9 + .025 * fleck + stain + .15 * scratches + dye,
         .028 * fleck + .055 * medium + .07 * scratches, .411 + .042 * medium - 1.4 * stain +
         .023 * speck + .064 * scratches, .93 + 1.6 * stain)
    maps(folder, 'Hide', .866 + .041 * grit + .03 * low + dye + .018 * speck,
         .081 * grit + .027 * speck + .036 * medium, .555 + .03 * speck + .05 * grit - dye)



def strands(folder=TEXTURES):
    """Four hand-combed strips. A soft edge survives mip reduction on fine hairs."""
    from PIL import ImageDraw, ImageFilter
    rng = np.random.default_rng(839581)
    width, height = 256, 1024
    alpha = Image.new('L', (4 * width, height))
    light = Image.new('L', alpha.size, 188)
    da, dl = ImageDraw.Draw(alpha), ImageDraw.Draw(light)
    # Fine hairline, denser swept section, silver beard, frayed reed.
    for lane, (n, thickness, bend, fade) in enumerate(((22, 3, 26, .28), (42, 4, 14, .18),
                                                       (33, 4, 21, .32), (18, 8, 17, .25))):
        for _ in range(n):
            start = rng.uniform(.024, .21)
            end = rng.uniform(.728, .981)
            x0 = rng.normal(.5, .212)
            twist = rng.uniform(-bend, bend)
            wave = rng.uniform(1.1, 2.)
            phase = rng.uniform(0., 5.)
            pigment = int(rng.integers(120, 241))
            strength = int(rng.integers(128, 255))
            last = None
            for u in np.linspace(0., 1., 76):
                along = start + (end - start) * u
                x = width * (.5 + (x0 - .5) * (1. - fade * u))
                x += twist * np.sin(phase + wave * u) + 4. * np.sin(phase + 9. * u)
                x = lane * width + np.clip(x, 8., width-8.)
                y = (1. - along) * height
                if last:
                    t = min(1., (1. - u) * 4., u * 7.)
                    w = max(1, round(thickness * (.6 + .48 * t)))
                    dl.line([last, (x, y)], fill=pigment, width=w+2)
                    da.line([last, (x, y)], fill=round(strength * t), width=w)
                last = (x, y)
    image = Image.merge('RGBA', (light, light, light, alpha.filter(ImageFilter.GaussianBlur(.67))))
    folder.mkdir(parents=True, exist_ok=True)
    image.save(folder / 'T_SJ_Fibres_DA.png')


if __name__ == '__main__':
    import hair_atlas
    generate()
    hair_atlas.strands()
