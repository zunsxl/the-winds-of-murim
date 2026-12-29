"""Feather the old skin bake boundary under the weaver's left ear.

Run after stage_textures, on the two original body maps in the export.
The face atlas, rig, expressions and mesh are unchanged.
"""
from pathlib import Path
import subprocess
import sys

import numpy as np


def _blend():
    """Follow the shade break in the 4096 body atlas, in top-down texels."""
    y, x = np.mgrid[3160:3370, 3840:4020]
    line = [(3907, 3223), (3918, 3247), (3916, 3267), (3926, 3289),
            (3947, 3306), (3960, 3312)]
    distance = np.full(x.shape, np.inf)
    for (a, b), (c, d) in zip(line, line[1:]):
        u, v = c - a, d - b
        t = np.clip(((x - a) * u + (y - b) * v) / (u * u + v * v), 0., 1.)
        distance = np.minimum(distance, np.hypot(x - a - t * u, y - b - t * v))
    fade = np.clip((34. - distance) / 23., 0., 1.)
    return (fade * fade * (3. - 2. * fade))[:, :, None]


def _paint(folder):
    from PIL import Image, ImageFilter

    fade = _blend()
    box = (3840, 3160, 4020, 3370)
    for tag in ('D', 'ORM'):
        path = folder / f'T_SJ2_Weaver_{tag}.png'
        with Image.open(path) as source:
            if source.size != (4096, 4096) or source.mode != 'RGB':
                raise ValueError('Expected the original weaver body maps')
            image = source.copy()
        patch = image.crop(box)
        original = np.asarray(patch, dtype=float)
        # Bring cheek and neck values together over a few millimetres. The
        # broad transition retains the natural shadow under the ear.
        soft = np.asarray(patch.filter(ImageFilter.GaussianBlur(12)))
        result = np.rint(original + fade * (soft - original)).astype('uint8')
        image.paste(Image.fromarray(result), box)
        image.save(path)


def apply(ctx):
    import bpy
    import core
    import hair

    folder = core.MAPS / 'Weaver'
    if ctx.p.i != 18 or core.MAPS != core.STAGE / 'Textures' or not folder.resolve().is_relative_to(core.WORK.resolve()):
        raise ValueError('Expected the staged weaver maps in Saved')
    subprocess.run([str(hair.PYTHON), '-B', __file__, str(folder)], check=True)
    for tag in ('D', 'ORM'):
        path = folder / f'T_SJ2_Weaver_{tag}.png'
        # Blender's //textures prefix denotes a blend-relative folder. On
        # Windows pathlib would parse that prefix as a network share.
        images = [im for im in bpy.data.images if im.name == path.name
                  or im.filepath.replace('\\', '/').rsplit('/', 1)[-1] == path.name]
        if not images:
            raise ValueError(f'Missing packed image {path.name}')
        data = path.read_bytes()
        for image in images:
            image.pack(data=data, data_len=len(data))
            if image.packed_file.data != data:
                raise ValueError(f'Could not replace {path.name}')


if __name__ == '__main__':
    _paint(Path(sys.argv[1]))
