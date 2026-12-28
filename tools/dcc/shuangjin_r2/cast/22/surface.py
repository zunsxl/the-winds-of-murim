"""Calmer dyes and wear for the new garments and props, as "finish" in surface.json says.

Run alone it thins the painted beard between moustache end and beard, between setin_cure.py and setin_dye.py:
    python -B cast/22/surface.py Saved/ShuangjinR2/surface/cured
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from setin_dye import dress  # noqa: E402,F401  called by surface.apply

PLACES, WIDE, MUCH = ((-.0335, -.0910, 1.5285), (.0385, -.0825, 1.5265)), .0085, .62     # bind pose, metres
SKIN = (150, 106, 86)


def smooth_beard(folder):
    """Stubble in place of a flat brown field: half way to skin in the middle, nothing at the rim."""
    import numpy as np
    from PIL import Image
    import core
    from setin_dye import palette_linear, palette_srgb, put
    from surface_atlas import Atlas, Mesh
    p = core.person(22)
    path = folder / p.key / core.map_path(p, 'D', True).name
    image = Image.open(path)
    whole = np.asarray(image.convert('RGB'))
    chart = Atlas(Mesh(22), image.width, slot=1)
    values = whole.reshape(-1, 3)[chart.texel].copy()
    share = sum(np.exp(-(np.linalg.norm(chart.P - np.array(q), axis=1) / WIDE)**2) for q in PLACES) * MUCH
    at = share > .02
    c = palette_linear(values[at])
    grain = (c / np.maximum(np.median(c, 0), 1e-4)).mean(1, keepdims=True).clip(.6, 1.5)
    c += (palette_linear(np.array(SKIN)) * grain - c) * share[at, None]
    values[at] = np.rint(palette_srgb(c) * 255.).astype('u1')
    put(image, whole, values, at, chart.texel, image.width, path)
    print(f'22 beard thinned on {at.sum()} texels')


if __name__ == '__main__':
    smooth_beard(Path(sys.argv[1]))
